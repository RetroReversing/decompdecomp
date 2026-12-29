"""Compare Off Road Challenge's objects with the ROM (forks/offroadkit.py runs this in the project folder).

The repository's own scripts know where each file's code lives and how its relocations resolve; this applies them to
the objects the GNUmakefile built and writes which files are identical to the ROM."""

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root, binutils = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    sys.path.insert(0, str(root / "scripts"))
    import c_modules
    import kmc_text_blob

    from_tools = {name: next(str(p) for p in binutils.iterdir() if p.name.endswith(f"-{name}"))
                  for name in ("objcopy", "readelf")}
    rom = (root / "baseroms/offroad.us.z64").read_bytes()
    build = root / "build/dd"
    rows = c_modules.manifest_rows(root)
    modules = [(p, s, e) for p, s, e in c_modules.modules(root) if p.suffix == ".c"]
    ranges = []  # (source, first function, start, end)
    for path, start, end in modules:
        first = next((name for name, _size in rows if c_modules.address(name) == start), None)
        ranges.append((path, first, start, end))
    for name, size in rows:
        single = root / "src/c_targets" / f"{name}.c"
        address = c_modules.address(name)
        if single.is_file() and not any(s <= address < e for _p, s, e in modules):
            ranges.append((single, name, address, address + size))
    matched, different = [], []
    for source, first, start, end in ranges:
        rel = source.relative_to(root).as_posix()
        obj = build / Path(rel).with_suffix(".o")
        blob = obj.with_suffix(".bin")
        try:
            subprocess.run([from_tools["objcopy"], "-O", "binary", "--only-section=.text", str(obj), str(blob)],
                           check=True)
            offset = kmc_text_blob.read_function_symbol(from_tools["readelf"], obj, first)[0]
            kmc_text_blob.patch_known_relocations(root, from_tools["readelf"], obj, blob, start - offset,
                                                  kmc_text_blob.source_section_addrs(first, source))
            data = blob.read_bytes()[offset:]
            want = rom[c_modules.rom_offset(start):][:end - start]
            # (A file's object may stop short of its range by alignment padding, or add its own.)
            same = (len(data) >= len(want) - 12 and data[:len(want)] == want[:len(data)]
                    and not any(data[len(want):]) and not any(want[len(data):]))
        except (Exception, SystemExit) as error:  # (the repository's scripts report failures by exiting)
            print(f"{rel}: {error}")
            same = False
        (matched if same else different).append(rel)
    (build / "verified.json").write_text(json.dumps({"matched": matched, "different": different}), encoding="utf-8")
    print(f"{len(matched)} of {len(ranges)} files identical to the ROM")
    for rel in different:
        print(f"differs: {rel}")
    return 1 if different or not matched else 0


if __name__ == "__main__":
    raise SystemExit(main())
