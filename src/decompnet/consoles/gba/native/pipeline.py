"""Compile a GBA project's C for this computer and link it with the hardware layer (consoles/gba/native).

1. Each function's C with its header, preprocessed as agbcc's builds do with PORT defined, made ready for clang
   (matched/source.py), and compiled by the pinned Zig's clang to LLVM IR for a 64-bit Mac: "does the C compile for 64-bit".
2. Everything it names is placed (place.py): "what's missing to link".
3. When nothing the game needs is missing: each file's IR is lowered (lower.py) and compiled, the tables the hardware layer
   reads are written, what the game's start-up code leaves in RAM is recorded, and this computer's compiler links them with
   runtime.c and the pinned mGBA's core into one program.

Every made file keeps the hash of what it was made from beside it, so a rebuild redoes only what changed.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import platform
import re
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

from .... import toolchains
from ....port import pc_compile
from ....port.wasm import build as wasm_build  # (as a module: it imports the consoles)
from .. import emulator
from ..matched import pipeline as shared
from ..matched import source
from ..matched.pipeline import BuildError, _first_error, _run
from . import lower
from .place import GROUPS, ROM, Placement

HERE = Path(__file__).parent
STEPS = ("Compiling the C for 64-bit", "Checking what's missing", "Compiling the game", "Linking")
CHECK_TOOLS = ("arm-gnu", "agbcc", "zig")
JOBS = 3
STARTS = ("AgbMain", "main", "Main", "agb_main", "GameMain")
SECTION = "__GDATA,__data"
WINDOW = 0x142000000  # the game's data and stack: no console address has this low half, wherever macOS slides the program
VECTOR = 0x03007FFC  # where the BIOS finds the interrupt handler
OWN_C = "port/native"  # the project's folder of C written for the port
FRAMEWORKS = ("CoreFoundation",)
_LONG_LONG = re.compile(r"\blong\s+(?:int\s+)?long\b|\blong\s+(unsigned|signed)\s+long\b")
_SUFFIX = re.compile(r"\b(0[xX][0-9a-fA-F]+|\d+)([uU]?)[lL]([uU]?)\b")
_TOKENS = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")


def target() -> str:
    """What the C is compiled for: a Mac like this one, and an Apple Silicon Mac when this isn't one (the check is the same)."""
    return "x86_64-macos" if sys.platform == "darwin" and platform.machine() == "x86_64" else "aarch64-macos"


def refusal() -> str | None:
    """Why this computer can't run the port (None: it can)."""
    return None if sys.platform == "darwin" else "The native port runs on macOS only so far. Its checks work here."


def words(text: str) -> str:
    """The preprocessed C with `long` the 32 bits it is on the console."""
    kept: list[str] = []
    text = _TOKENS.sub(lambda m: kept.append(m[0]) or f"\x01{len(kept) - 1}\x02", text)
    text = _LONG_LONG.sub(lambda m: f"{m[1]} __port_wide" if m[1] else "__port_wide", text)
    text = re.sub(r"\blong\s+double\b", "double", text)
    text = re.sub(r"\blong\s+int\b|\bint\s+long\b", "int", text)
    text = re.sub(r"\blong\s+(unsigned|signed)(\s+int\b)?", r"\1 int", text)
    text = re.sub(r"\blong\b", "int", text).replace("__port_wide int", "__port_wide").replace("__port_wide", "long long")
    text = _SUFFIX.sub(r"\1\2\3", text)
    return re.sub("\x01(\\d+)\x02", lambda m: kept[int(m[1])], text)


def flags() -> list[str]:
    return ["-target", target(), *shared.IR_FLAGS[2:], "-fcommon", "-fno-stack-protector"]


def tools(log=print) -> dict:
    for tool in CHECK_TOOLS:
        toolchains.ensure(tool, log=log)
    exe = ".exe" if os.name == "nt" else ""
    return {"zig": toolchains.binary("zig"), "agbcc": toolchains.path("agbcc"), "cpp": toolchains.path("arm-gnu") / "bin" / f"arm-none-eabi-cpp{exe}",
            "key": wasm_build._digest(*(toolchains.fingerprint(toolchains.get(t)) for t in CHECK_TOOLS), target(),
                                      *((HERE / n).read_bytes() for n in ("lower.py", "pipeline.py")), Path(source.__file__).read_bytes(),
                                      Path(shared.__file__).read_bytes(), Path(lower.shared.__file__).read_bytes(), Path(lower.beir.__file__).read_bytes())}


def compile_file(file: dict, folder: Path, use: dict, env: dict) -> dict:
    """One file's IR and what it has and needs: {"facts"} or {"why", "kind", "line"}. `file`: stem, c, own (the functions it is for; None: all)."""
    src, record, ir = (folder / f"{file['stem']}{x}" for x in (".c", ".json", ".ll"))
    key = wasm_build._digest(file["c"], json.dumps(sorted(file["own"]) if file["own"] else None), use["key"])
    if wasm_build._fresh(record, key):
        return json.loads(record.read_text(encoding="utf-8"))
    out: dict = {}
    try:
        src.write_text(file["c"], encoding="utf-8")
        done = _run([use["cpp"], "-nostdinc", "-undef", "-P", "-DPORT=1", "-I", use["agbcc"] / "include", src], folder)
        if done.returncode:
            raise lower.Refused("its C doesn't preprocess: " + _first_error(done.stderr))
        if why := source.refusal(done.stdout):
            out["kind"] = "assembly"
            raise lower.Refused(why)
        text = words(source.portable(done.stdout))
        for name in file["own"] or ():
            if re.search(rf"\bstatic\b[^;{{}}()]*\b{re.escape(name)}\s*\(", text):  # or clang leaves it out
                text += f"\nstatic __typeof__({name}) {name} __attribute__((used));\n"
        src.write_text(text, encoding="utf-8")
        done = shared.clang([use["zig"], "cc", *flags(), src, "-o", ir], src, folder, env)
        if done.returncode:
            message = shared.clang_error(done)
            out["kind"] = pc_compile.kind("error", message, None, False)
            raise lower.Refused("a current compiler refuses its C: " + message)
        module = lower.Module(ir.read_text(encoding="utf-8"), set(file["own"]) if file["own"] else None)
        if file["own"] and set(file["own"]) - module.own:
            raise lower.Refused("its C doesn't define it under its own name")
        out["facts"] = module.facts()
    except lower.Refused as why:
        out = {"kind": out.get("kind", "other"), "why": str(why)}
    except (ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
        out = {"kind": "other", "why": f"its compiled form couldn't be read ({type(error).__name__}: {error})"}
    record.write_text(json.dumps(out), encoding="utf-8")
    wasm_build._stamp(record, key)
    return json.loads(json.dumps(out))


def _each(items, work, step, phase: str, stop) -> dict:
    """{item index: work(item)}, a few at once, with progress and Stop."""
    out = {}
    step(phase, 0, len(items))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(JOBS, os.cpu_count() or 1)) as pool:
        futures = {pool.submit(work, item): i for i, item in enumerate(items)}
        try:
            for n, future in enumerate(concurrent.futures.as_completed(futures), 1):
                if stop():
                    raise BuildError("Stopped.")
                out[futures[future]] = future.result()
                step(phase, n, len(items))
        except BaseException:
            for future in futures:
                future.cancel()
            raise
    return out


def entered(image: bytes) -> int | None:
    """Where the cartridge's start-up code (ARM assembly, the header's branch leads to it) enters the game's C: the address it loads
    last and jumps to."""
    word = lambda at: int.from_bytes(image[at:at + 4], "little")  # noqa: E731
    if word(0) >> 24 != 0xEA:
        return None
    at, loaded = ((word(0) & 0xFFFFFF) << 2) + 8, {}
    for at in range(at, min(at + 0x200, len(image) - 3), 4):
        op = word(at)
        if op & 0xFFFF0000 == 0xE59F0000:  # ldr rN, [pc, #n]
            loaded[op >> 12 & 15] = word(at + 8 + (op & 0xFFF))
        elif op & 0xFFFFFFF0 == 0xE12FFF10 and ROM <= loaded.get(op & 15, 0) < ROM + len(image):  # bx rN
            return loaded[op & 15]
    return None


def _environment(out: Path) -> dict:
    cache = Path(os.environ.get("DECOMPNET_ZIG_CACHE") or out / "zig-cache")
    return {**os.environ, "ZIG_GLOBAL_CACHE_DIR": str(cache), "ZIG_LOCAL_CACHE_DIR": str(cache)}


class Project:
    """What a build is made from. `functions`: every function, each {name, vram, size, thumb, code, status} with `c` (its C with the
    header it compiles with) when it is matched, `why` when that C is known not to do, `library` when it's proven library code.
    `extra`: {file name: C} written for the port. `address(name)`, `next_after(address)`: the project's names. `image`: the ROM."""

    def __init__(self, functions: list[dict], extra: dict[str, str], address, next_after, image: bytes):
        self.functions, self.extra, self.address, self.next_after, self.image = functions, extra, address, next_after, image


def check(project: Project, out: Path, *, log=print, stop=lambda: False, step=lambda phase, done=None, total=None: None):
    """Compile all of the C and place what it names: (the report's counts, Placement, the files the game needs, the files)."""
    objects = Path(out) / "o"
    objects.mkdir(parents=True, exist_ok=True)
    use, env = tools(log), _environment(Path(out))
    files = [{"stem": f"port_{re.sub(r'[^A-Za-z0-9_]', '_', Path(n).stem)}", "c": c, "own": None, "name": n} for n, c in sorted(project.extra.items())]
    files += [{"stem": f"{f['vram']:08x}", "c": f["c"], "own": [f["name"]], "name": f["name"]} for f in project.functions if f.get("c") and "why" not in f]
    if not files:
        raise BuildError("No function is matched yet, so there is no C to compile.")
    results = _each(files, lambda f: compile_file(f, objects, use, env), step, STEPS[0], stop)
    step(STEPS[1])
    facts, failed = {}, {}
    for i, f in enumerate(files):
        r = results[i]
        if "facts" in r:
            facts[f["stem"]] = r["facts"]
        else:
            failed[f["name"]] = r
    # C written for the port stands in for the function's own
    own = {n for f in files if f["own"] is None and f["stem"] in facts for n in facts[f["stem"]]["defines"]}
    for f in files:
        if f["own"] and f["own"][0] in own:
            facts.pop(f["stem"], None)
            failed.pop(f["name"], None)
    functions = [{**f, "why": failed[f["name"]]["why"]} if f["name"] in failed else f for f in project.functions]
    if broken := [n for n in project.extra if n in failed]:
        raise BuildError(f"{OWN_C}/{broken[0]} doesn't compile: {failed[broken[0]]['why']}")
    place = Placement(facts, functions, project.address, project.next_after, project.image)
    starts = next((n for n in STARTS if n in place.byname or n in place.home), None)
    if starts is None and (at := entered(project.image)) and (main := place.at.get(at & ~1)):
        starts = main["name"]
    begins = place.byname.get(starts) if starts else None
    roots = [starts] if starts else []
    if begins and emulator.installed() is not None and (handler := first_handler(start_file(project, begins, Path(out), use), project)):
        roots.append(handler)
    needed = place.needed(roots or sorted(place.home))  # (no start: all of the C there is)
    return {"files": files, "failed": failed, "own": sorted(own), "start": starts}, place, needed, use, env


def report(project: Project, found: dict, place: Placement, needed: set[str]) -> dict:
    """The check's result as the Porting tab reads it: "pc" as port/pc_compile.py's summary and "link" as port/pc_link.py's report."""
    matched = [f for f in project.functions if f.get("c") and f["name"] not in found["own"]]
    refused = {f["name"]: {"kind": "other", "why": f["why"]} for f in matched if "why" in f} | found["failed"]
    kinds: dict[str, list[str]] = {}
    for name, r in sorted(refused.items()):
        kinds.setdefault(r["kind"], []).append(name)
    pc = {"target": target(), "total": len(matched), "ok": len(matched) - len(refused), "warned": 0, "failed": len(refused),
          "kinds": [{"kind": k, "about": pc_compile.KINDS[k].replace("MIPS ", "ARM "), "functions": len(kinds[k]), "examples": kinds[k][:12]}
                    for k in pc_compile.KINDS if k in kinds],
          "failures": [{"name": n, "kinds": [r["kind"]], "message": r["why"], "line": 0, "file": ""} for n, r in sorted(refused.items())]}
    wanted = {n: m for n, m in place.missing.items() if m.get("needed")}
    groups = []
    for kind, about in GROUPS.items():
        names = sorted((n for n, m in wanted.items() if m["kind"] == kind), key=lambda n: (-len(wanted[n]["users"]), n))
        if names:
            groups.append({"kind": kind, "about": about, "symbols": len(names), "examples": names[:12],
                           "users": len(set().union(*(wanted[n]["users"] for n in names)))})
    link = {"functions": len(place.files), "unread": len(refused), "zeroed": 0, "undefined": len(wanted) + (0 if found["start"] else 1),
            "provided": len(place.supplied), "groups": groups, "duplicates": [], "needed": len(needed), "start": found["start"],
            "missing": [{"name": n, "kind": m["kind"], "why": m["why"], "users": len(m["users"]), "example": min(m["users"])}
                        for n, m in sorted(wanted.items(), key=lambda x: (-len(x[1]["users"]), x[0]))]}
    if not found["start"]:
        link["missing"].insert(0, {"name": STARTS[0], "kind": "address", "users": 0, "example": "",
                                   "why": "where the game's C starts isn't known: name that function AgbMain or main"})
    return {"pc": pc, "link": link,
            "data": {"console": sum(v.startswith("inttoptr") for v in place.values.values()), "moved": len(place.moved), "own": len(place.free)}}


# ---- the tables the hardware layer reads ----

def tables(place: Placement, linked: set[str], project: Project, start: str) -> str:
    """tables.c: the functions by address, the data the port moved, and what it supplies itself."""
    functions, supplied, declared = [], [], []
    for f in sorted(project.functions, key=lambda f: f["vram"]):
        name = f["name"]
        if place.at.get(f["vram"]) is not f and place.at[f["vram"]]["name"] != name:
            continue
        here = name in place.supplied or place.home.get(name) in linked
        if name in place.supplied:
            how = place.supplied[name]
            body = []
            if how[0] == "bios":
                for one in how[1]:
                    body.append(f"r[{one[1]}] = {one[2]};" if one[0] == "set" else f"port_swi({one[1]}, r);" if one[0] == "swi" else "r[0] = r[1];")
            elif how[0] == "runtime":
                body.append(f"r[0] = port_rt_{how[1]}(r);")
            supplied.append(f"u64 game__{name}(u64 a, u64 b, u64 c, u64 d) {{ u64 r[4] = {{a, b, c, d}}; {' '.join(body)} return r[0]; }}")
        elif here:
            declared.append(f"extern void game__{name}(void);")
        code = place.at[f["vram"]]["code"]
        offset = project.image.find(code) if not ROM <= f["vram"] < ROM + len(project.image) else f["vram"] - ROM
        functions.append(f'{{0x{f["vram"]:08x}u, {len(code)}u, 0x{max(offset, 0):x}u, {f"(void *)game__{name}" if here else "0"}, {json.dumps(name)}}},')
    for name, at in place.synthetic.items():
        if place.home[name] in linked:
            declared.append(f"extern void game__{name}(void);")
            functions.append(f'{{0x{at:08x}u, 0, 0, (void *)game__{name}, {json.dumps(name)}}},')
    # a function only unused code calls: calling it says so
    absent = {place.canonical(n) for file in linked for n in place.files[file]["calls"] if not place.have(n) or
              (place.canonical(n) in place.home and place.home[place.canonical(n)] not in linked)}
    supplied += [f"void game__{n}(void) {{ port_missing({json.dumps(n)}); }}" for n in sorted(absent)]
    shapes, moved, room = [], [], []
    for i, (name, m) in enumerate(sorted(place.moved.items(), key=lambda x: x[1]["at"])):
        used = m["defined"] and any(place.files[f]["data"].get(name, {}).get("how") == "defines" for f in linked)
        if m["defined"] and not used:
            continue
        shapes.append(f"static const struct port_field fields_{i}[] = {{{','.join(f'{{{a},{b},{s},{int(p)}}}' for a, b, s, p in m['fields'])}}};")
        size = m["count"] * m["size"]
        room.append(f"extern unsigned char game__{name}[];" if m["defined"] else
                    f'OWN unsigned char game__{name}[{size}] = {{0}};')
        moved.append(f'{{0x{m["at"]:08x}u, {m["count"]}u, {m["size32"]}u, {m["size"]}u, {len(m["fields"])}u, fields_{i}, game__{name}, '
                     f'{int(m["defined"])}, {json.dumps(name)}}},')
    return "\n".join([
        '#include "runtime.h"', f'#define OWN __attribute__((section("{SECTION}"), aligned(8)))', *declared, *supplied,
        "const struct port_function port_functions[] = {", *functions, "{0}};", f"const u32 port_function_count = {len(functions)};",
        *shapes, *room, "const struct port_moved port_moved[] = {", *moved, "{0}};", f"const u32 port_moved_count = {len(moved)};",
        f"const u32 port_rom_crc = 0x{zlib.crc32(project.image):08x}u;",
        f"void port_main(void) {{ ((void (*)(u64, u64))game__{start})(0, 0); }}", ""])


def start_memory(image: bytes, function: dict, folder: Path) -> bytes:
    """What RAM holds when the game's C starts: the start-up code is assembly the port doesn't run, so the reference emulator runs it, up to
    `function`'s first instruction (a copy of the ROM loops there)."""
    if emulator.ensure() is None:
        raise BuildError("The reference emulator (mGBA) isn't installed, and the port is built on its hardware: install it under "
                         "Compilers & tools → Tools.")
    looped = bytearray(image)
    at = function["vram"] - ROM
    looped[at:at + 4] = b"\xfe\xe7\xfe\xe7" if function["thumb"] else b"\xfe\xff\xff\xea"
    with tempfile.TemporaryDirectory(prefix="native-start-", dir=folder) as tmp:
        rom, dump = Path(tmp) / "start.gba", Path(tmp) / "ram"
        rom.write_bytes(looped)
        emulator.run(rom, 30, dumps={30: dump})
        return dump.read_bytes()


def start_file(project: Project, start: dict, out: Path, use: dict) -> bytes:
    """`start_memory`, kept until the ROM or where its C starts changes."""
    memory = out / "start.ram"
    key = wasm_build._digest(project.image, json.dumps([start["vram"], start["thumb"]]), use["key"])
    if not wasm_build._fresh(memory, key):
        memory.write_bytes(start_memory(project.image, start, out))
        wasm_build._stamp(memory, key)
    return memory.read_bytes()


def first_handler(memory: bytes, project: Project) -> str | None:
    """The interrupt handler the start-up code sets: nothing in the C names it, and the game needs it."""
    address = int.from_bytes(emulator.read(memory, VECTOR, 4), "little")
    if address >> 24 not in (2, 3):
        return next((f["name"] for f in project.functions if f["vram"] == address & ~1), None)
    found = [f for f in project.functions if len(f["code"]) >= 4 and emulator.read(memory, address & ~1, len(f["code"])) == f["code"]]
    return max(found, key=lambda f: len(f["code"]))["name"] if found else None


def start_records(memory: bytes, image: bytes) -> bytes:
    """`start_memory` as a list of copies from the ROM ("the start-up code copied this") and, for what isn't in it, values:
    (0, address, size, ROM offset) or (1, address, size, bytes)."""
    out = []
    for base, size, offset in emulator.REGIONS[:2]:
        ram, at = memory[offset:offset + size], 0
        while at < size:
            if not any(ram[at:at + 4]):
                at += 4
                continue
            end, quiet = at, 0
            while end < size and quiet < 32:
                quiet = 0 if any(ram[end:end + 4]) else quiet + 4
                end += 4
            end -= quiet
            while at < end:
                low, length = 0, 0
                if (found := image.find(ram[at:at + min(16, end - at)])) >= 0 and end - at >= 8:
                    low, length = found, min(16, end - at)
                    while at + length < end and low + length < len(image) and image[low + length] == ram[at + length]:
                        length += 1
                    length = max(4, length & ~3)
                    out.append(struct.pack("<4I", 0, base + at, length, low))
                    at += length
                else:
                    out.append(struct.pack("<4I", 1, base + at, 4, 0) + ram[at:at + 4])
                    at += 4
    io = emulator.REGIONS[2][2]
    waits = memory[io + 0x204:io + 0x206]
    return b"".join([*out, struct.pack("<4I", 2, 0x04000204, int.from_bytes(waits, "little"), 0)])


# ---- the program ----

def program(out: Path, window: bool = False) -> Path:
    return Path(out) / ("game-window" if window else "game")


def build(project: Project, out: Path, *, window: bool = False, log=print, stop=lambda: False,
          step=lambda phase, done=None, total=None: None) -> dict:
    """The check and, when nothing is missing and this computer can run it, the program with no window (`window`: the window's too): the
    report, with "linked"."""
    out = Path(out)
    found, place, needed, use, env = check(project, out, log=log, stop=stop, step=step)
    result = report(project, found, place, needed)
    result["linked"] = False
    if result["link"]["undefined"] or refusal():
        return result
    lacking = {n for n, m in place.missing.items() if m["kind"] in ("address", "union", "conflict") and n not in place.byname}
    linked = {f for f, facts in place.files.items() if f in needed or not lacking & {*facts["data"], *facts["calls"]}}
    costs = {f["name"]: shared.original_cost(f["code"], f["thumb"]) for f in project.functions if f["name"] in place.home and f["code"]}
    objects = out / "o"

    def compile_one(stem: str):
        ir, lowered, obj = objects / f"{stem}.ll", objects / f"{stem}.native.ll", objects / f"{stem}.o"
        module = lower.Module(ir.read_text(encoding="utf-8"), set(place.files[stem]["defines"]))
        cost = {n: (costs[n][0], -float(costs[n][1])) for n in place.files[stem]["defines"] if n in costs}
        try:
            text = module.lower(place, cost, SECTION)
        except lower.Refused as why:
            return stem, str(why)
        except (ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
            return stem, f"its compiled form couldn't be read ({type(error).__name__}: {error})"
        key = wasm_build._digest(text, use["key"])
        if not wasm_build._fresh(obj, key):
            lowered.write_text(text, encoding="utf-8")
            done = _run([use["zig"], "cc", "-target", target(), "-O2", "-fno-sanitize=all", "-Wno-everything", "-c", lowered, "-o", obj], objects, env)
            if done.returncode:
                return stem, "its lowered form doesn't compile: " + _first_error(done.stderr)
            wasm_build._stamp(obj, key)
        return stem, None

    made = _each(sorted(linked), compile_one, step, STEPS[2], stop)
    if bad := {stem: why for stem, why in made.values() if why}:
        names = {stem: place.files[stem]["defines"][0] for stem in bad}
        result["link"]["undefined"] += len(bad)
        result["link"]["missing"] += [{"name": names[s], "kind": "refused", "why": w, "users": 1, "example": ""} for s, w in sorted(bad.items())]
        result["link"]["groups"].append({"kind": "refused", "about": GROUPS["refused"], "symbols": len(bad), "examples": sorted(names.values())[:12],
                                         "users": len(bad)})
        return result
    step(STEPS[3])
    (out / "tables.c").write_text(tables(place, linked, project, found["start"]), encoding="utf-8")
    start = place.byname.get(found["start"])
    if start is None:
        raise BuildError(f"{found['start']} has no address in the project, so what the game's start-up code does isn't known.")
    (out / "start.bin").write_bytes(start_records(start_file(project, start, out, use), project.image))
    core = emulator.ensure(log)
    if core is None:
        raise BuildError("The reference emulator (mGBA) isn't installed, and the port is built on its hardware.")
    core = emulator.current(core, log)
    host = wasm_build.host_compiler(use["zig"])
    listed = out / "objects.txt"
    listed.write_text("\n".join(str(objects / f"{s}.o") for s in sorted(linked)), encoding="utf-8")
    for shown in (False, True) if window else (False,):
        sources, extra = [HERE / "runtime.c", out / "tables.c"], []
        if shown:
            sdl = toolchains.ensure("sdl3", log=log)
            sources.append(HERE / "window.c")
            extra = ["-DPORT_WINDOW=1", "-I", sdl / "include", sdl / "libSDL3.0.dylib", f"-Wl,-rpath,{sdl}"]
        pending = out / "pending-game"
        done = _run([*host, "-O2", "-std=gnu11", "-w", *(core / emulator.DEFINES).read_text(encoding="utf-8").split(), "-I", core / "include",
                     "-I", HERE, *sources, *extra, f"@{listed}", core / emulator.LIBRARY, "-lm",
                     *(x for f in FRAMEWORKS for x in ("-framework", f)), f"-Wl,-segaddr,__GDATA,0x{WINDOW:x}", "-o", pending], out, env)
        if done.returncode:
            raise BuildError(f"The port didn't link: {_first_error(done.stderr)}\n{done.stderr.strip()[-900:]}")
        pending.replace(program(out, shown))
    shutil.copyfile(core / "LICENSE", out / "mGBA-LICENSE.txt")
    result["linked"] = True
    result["files"] = len(linked)
    return result
