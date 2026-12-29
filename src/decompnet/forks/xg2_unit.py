"""Build one XG2 function, or plan them all (forks/xg2kit.py runs this in the project folder).

`plan` lists the functions, checks that src/ compiles to the ROM's bytes, writes the targets and the makefile.
`unit NAME` compiles one file and writes its object with the addresses filled in, as the ROM has them."""

import concurrent.futures
import json
import re
import shlex
import struct
import subprocess
import sys
from pathlib import Path

PLAN = Path(".decomp-wtf/xg2.json")
FLAGS = "-O2 -ffast-math"
RETURN = 0x03E00008  # jr $ra


def repository():
    sys.path.insert(0, str(Path("tools").resolve()))
    import cc

    return cc


def run(args: list) -> None:
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise SystemExit((done.stdout + done.stderr).strip()[-4000:] or f"{args[0]} failed")


def compile_source(cc, source: Path, base: Path) -> None:
    """The steps of the repository's tools/cc.py, without its Windows paths and WSL."""
    tools = Path(".decomp-wtf/toolchain").resolve()
    body = source.read_text(encoding="utf-8", errors="replace")
    base.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".s", ".obj", ".o"):
        Path(f"{base}{suffix}").unlink(missing_ok=True)
    Path(f"{base}.i").write_text(cc.preprocess(Path("include/common.h").read_text(encoding="utf-8") + "\n" + body),
                                 encoding="utf-8")
    extra = re.search(r"/\*\s*CC_FLAGS:\s*(.*?)\s*\*/", body)
    flags = (FLAGS + (" " + extra[1] if extra else "")).split()
    wibo = tools / "wibo/wibo"
    run([wibo, tools / "sn/cc1n64.exe", "-quiet", *flags, "-o", f"{base}.s", f"{base}.i"])
    run([wibo, tools / "sn/asn64.exe", "-q", "-G0", f"{base}.s", "-o", f"{base}.obj"])
    run([tools / "psyq/psyq-obj-parser", f"{base}.obj", "-o", f"{base}.o", "-b", "-n"])


def object_file(path: Path, address: int, data: bytes) -> None:
    words = struct.unpack(f">{len(data) // 4}I", data)
    name = f"func_{address:08X}"
    text = [".set noreorder", ".section .text", f".globl {name}", f".type {name}, @function", f"{name}:",
            *(f".word 0x{w:08X}" for w in words), f".size {name}, . - {name}", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    listing = Path(f"{path}.words.s")
    listing.write_text("\n".join(text), encoding="utf-8")
    run([Path(".decomp-wtf/toolchain/binutils/mips-ps2-decompals-as").resolve(), "-EB", "-mips3", "-mabi=32",
         "-o", path, listing])
    listing.unlink()


def verdict(cc, code: bytes, source: Path, base: Path, address: int, size: int) -> tuple[bool, str, bytes]:
    """(matches, the repository's message, the function's bytes as it would be linked)."""
    cc._sizes = {address: size}
    cc._lh.clear()
    ok, message = cc.check(str(source), f"{base}", code, False, address) if Path(f"{base}.o").is_file() else (
        False, "no object", None)
    if not cc.LAST:
        raise SystemExit(f"{source}: {message}")
    mine, mask = cc.LAST["mine"], cc.LAST["mask"]
    target = code[address - cc.VRAM:address - cc.VRAM + len(mine)]
    # What needs the linker (.rodata addresses) is taken from the ROM, unless that alone would hide a difference
    # the repository's own check found (a float literal with another value).
    filled = bytearray()
    for i, m in enumerate(mask[:len(mine) // 4]):
        a, = struct.unpack_from(">I", mine, 4 * i)
        b = struct.unpack_from(">I", target, 4 * i)[0] if 4 * i + 4 <= len(target) else a
        filled += struct.pack(">I", (a & m) | (b & ~m & 0xFFFFFFFF))
    if not ok and bytes(filled) == code[address - cc.VRAM:address - cc.VRAM + size]:
        filled = bytearray(mine)
    return ok, message, bytes(filled)


def unit(name: str) -> None:
    cc = repository()
    entry = next(u for u in json.loads(PLAN.read_text(encoding="utf-8"))["units"] if u["name"] == name)
    out = Path("build/xg2") / f"{name}.o"
    out.unlink(missing_ok=True)
    source, base = Path(entry["source"]), out.with_suffix("")
    compile_source(cc, source, base)
    # (check() reads "<base>.o", the parser's output; the linked object replaces it)
    _ok, _message, linked = verdict(cc, cc.code_image(), source, base, entry["address"], entry["size"])
    object_file(out, entry["address"], linked)


def end_of(code: bytes, start: int, limit: int) -> int | None:
    """An unfinished function's size: up to the delay slot of the last return before the next known function."""
    words = struct.unpack(f">{(limit - start) // 4}I", code[start:start + (limit - start) // 4 * 4])
    returns = [i for i, w in enumerate(words) if w == RETURN]
    return (returns[-1] + 2) * 4 if returns else None


def plan(jobs: int) -> None:
    cc = repository()
    run([sys.executable, "-B", "tools/extract_code.py", "baserom.us.z64"])
    code = cc.code_image()
    matched = {int(p.stem, 16): p for p in Path("src").glob("*/*.c") if re.fullmatch("[0-9A-F]{8}", p.stem)}
    drafts = {int(p.stem, 16): p for p in Path("port/drafts").glob("*.c")
              if re.fullmatch("[0-9A-F]{8}", p.stem) and int(p.stem, 16) not in matched}
    known = set(matched) | set(drafts)
    for file in ("symbol_addrs.txt", "undefined_funcs_auto.txt"):
        if Path(file).is_file():
            known |= {int(x, 16) for x in re.findall(r"func_([0-9A-F]{8})\b", Path(file).read_text(encoding="utf-8"))}

    def one(item):
        address, source = item
        name = source.with_suffix("").as_posix()
        base = Path("build/xg2") / name
        try:
            compile_source(cc, source, base)
        except SystemExit as error:
            return address, source, name, base, str(error)
        return address, source, name, base, ""

    with concurrent.futures.ThreadPoolExecutor(max(1, jobs)) as pool:
        built = list(pool.map(one, sorted({**drafts, **matched}.items())))
    units, wrong, left = [], [], []
    for address, source, name, base, error in built:
        start = address - cc.VRAM
        if address in matched:
            if error:
                wrong.append(f"{source}: {error[:300]}")
                continue
            ok, message, linked = verdict(cc, code, source, base, address, 0)
            if not ok:
                wrong.append(f"{source}: {message[:300]}")
                continue
            size = len(linked)
        else:
            after = min([x for x in known if x > address] or [cc.VRAM + len(code)])
            size = end_of(code, start, min(after - cc.VRAM, len(code)))
            if size is None:
                left.append(source.as_posix())
                continue
        object_file(Path(".decomp-wtf/expected") / f"{name}.o", address, code[start:start + size])
        units.append({"name": name, "source": source.as_posix(), "address": address, "size": size})
    if wrong:
        raise SystemExit(f"{len(wrong)} of the repository's matched files do not compile to your ROM's bytes:\n"
                         + "\n".join(wrong[:10]))
    if not units:
        raise SystemExit("There are no functions to measure.")
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"units": units}, indent=1), encoding="utf-8")
    write_makefile(units)
    for _address, _source, _name, base, _error in built:
        Path(f"{base}.o").unlink(missing_ok=True)  # (the unlinked objects: make builds the linked ones)
    print(f"{len(units)} functions; {len(matched)} files in src/ are your ROM's bytes"
          + (f"; no size found for {', '.join(left)}" if left else ""))


def write_makefile(units: list) -> None:
    makefile = Path("GNUmakefile")
    head = makefile.read_text(encoding="utf-8").splitlines()[0]
    me = f"{shlex.quote(sys.executable)} -B {shlex.quote(str(Path(__file__).resolve()))}"
    lines = [head, ".DELETE_ON_ERROR:", "all: " + " ".join(f"build/xg2/{u['name']}.o" for u in units)]
    for u in units:
        lines += [f"build/xg2/{u['name']}.o: {u['source']} include/common.h", f"\t@{me} unit {u['name']}"]
    makefile.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    if sys.argv[1] == "plan":
        plan(int(sys.argv[2]))
    else:
        unit(sys.argv[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
