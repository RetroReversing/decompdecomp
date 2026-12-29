"""Plan and check Donald Duck's build with the app's compilers (forks/ddgqkit.py runs this in the project folder).

`plan` writes a GNUmakefile with each C file's compiler and settings, read from the repository's unit maps. `verify`
links each object alone, with the repository's own linker scripts, and compares it with the ROM."""

import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LINKS = ".decomp-wtf/toolchain"
EXTRA = ".decomp-wtf/extra"
BUILD = "build/dd"


def command(root: Path, unit, config: dict) -> str:
    """The repository's compile (matching/compiler.py), as a make recipe."""
    from units import optimization_flags

    flags = list(config["flags"][unit.family])
    if unit.opt is not None:
        flags = [f for f in flags if not f.startswith("-O")] + optimization_flags(unit.family, unit.opt)
    args = [f"$({unit.family.upper()})"]
    if unit.family == "gcc272":
        args.append(f"-B{LINKS}/kmc/")
    args += ["-nostdinc", *flags]
    for wanted, name in ((unit.matrix, "matrix"), (unit.breakpoints, "decoder_breaks")):
        if wanted:
            folder = root / EXTRA / name
            folder.mkdir(parents=True, exist_ok=True)
            module = __import__(name)
            for flag in module.interface(folder):
                if flag.startswith("-Wa,"):
                    flag = "-Wa," + str(folder / flag[4:])
                elif (folder / flag).is_file():
                    flag = str(folder / flag)
                args.append(flag)
    return " ".join([*args, "-Imatching/include", "-c", "-o", "$@", "$<"])


def plan(root: Path, units, config) -> None:
    lines = ["# Written by decompdecomp (forks/ddgq_check.py): one object for each function's C file.",
             f"GCC272 := {LINKS}/kmc/gcc", f"IDO53 := {LINKS}/ido53/cc", f"IDO71 := {LINKS}/ido71/cc", "",
             ".PHONY: objects"]
    objects = []
    for unit in units:
        source = unit.source.relative_to(root).as_posix()
        target = f"{BUILD}/{source[:-2]}.o"
        objects.append(target)
        lines += [f"{target}: {source}", "\t@mkdir -p $(dir $@)", f"\t{command(root, unit, config)}", ""]
    lines += ["objects: " + " ".join(objects), ""]
    (root / "GNUmakefile").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(objects)} source files to compile")


def verify(root: Path, units, addresses: dict, together: set) -> int:
    from elf import isolate
    from link import compare, single

    data = (root / "roms/ddgq.us.z64").read_bytes()
    work = Path(tempfile.mkdtemp()).resolve()

    def one(unit):
        folder = work / unit.name
        folder.mkdir()
        try:
            obj = root / BUILD / unit.source.relative_to(root).with_suffix(".o")
            (folder / "unit.o").write_bytes(isolate(obj.read_bytes(), unit.name, unit.pools)[0])
            got = single(folder, unit, {k: v for k, v in addresses.items() if k != unit.name})
            compare(data[unit.offset:unit.offset + unit.size], got, unit.address)
            return None
        except Exception as error:
            return str(error)

    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        results = list(pool.map(one, units))
    found = {"matched": [], "together": [], "different": []}
    for unit, error in zip(units, results):
        rel = unit.source.relative_to(root).as_posix()
        kind = "matched" if error is None else "together" if unit.name in together else "different"
        found[kind].append(rel)
        if kind == "different":
            print(f"differs: {rel}: {error.splitlines()[0] if error else ''}")
    (root / BUILD / "verified.json").write_text(json.dumps(found), encoding="utf-8")
    print(f"{len(found['matched'])} files identical to the ROM, {len(found['together'])} only when compiled together, "
          f"{len(found['different'])} different")
    return 1 if found["different"] or not found["matched"] else 0


def main() -> int:
    root = Path.cwd().resolve()
    os.environ["PATH"] = str(root / LINKS / "cross") + os.pathsep + os.environ.get("PATH", "")
    sys.path.insert(0, str(root / "matching"))
    import compiler
    import project
    from units import compilation_groups, load_map

    units, _padding, symbols = load_map()
    together = {u.name for group in compilation_groups(units) if len(group) > 1 for u in group}
    c_units = [u for u in units if u.family != "mips"]
    if sys.argv[1] == "plan":
        plan(root, c_units, project.read(compiler.LOCK))
        return 0
    # (a C function calls assembly ones too: every unit's name has an address)
    return verify(root, c_units, {**symbols, **{u.name: u.address for u in units}}, together)


if __name__ == "__main__":
    raise SystemExit(main())
