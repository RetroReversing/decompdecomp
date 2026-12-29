"""Compile a GBA project's C for this computer and link it with the hardware layer (consoles/gba/native).

1. Each function's C with its header, preprocessed as agbcc's builds do with PORT defined, made ready for clang
   (matched/source.py), and compiled by the pinned Zig's clang to LLVM IR with the console's layouts: "does the C compile".
2. Everything it names is placed (place.py): "what's missing to link". The game's hand-written assembly becomes C (translate.py).
3. Each file's IR is lowered to this 64-bit computer's code (lower.py) and compiled, the tables the hardware layer reads are written, what the game's
   start-up code leaves in RAM is recorded, and this computer's compiler links them with runtime.c and the pinned mGBA's core
   into one program. A function with no C for this computer is a stub that stops the game naming it, so the program plays as
   far as the C goes.
4. The program is run once with no window and no stops (`trial`), to list what it reaches that isn't there, in order.

A function without a match may bring `attempts`, C saved for it that compiles and isn't byte-identical: the first that compiles
here and agrees with the matched C about the data is used (never one app/native_port.py found to behave differently), and
counted apart from the matched C. SDK library functions bring none: they have the port's stand-ins (standins.py).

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
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

from .... import limits, toolchains
from ....port import pc_compile
from ....port.wasm import build as wasm_build  # (as a module: it imports the consoles)
from .. import emulator
from ..matched import pipeline as shared
from ..matched import source
from ..matched.pipeline import BuildError, _first_error, _run
from ..sdk_library import identify
from . import dispatch, lower
from .place import GROUPS, ROM, Placement
from .standins import STAND_INS

HERE = Path(__file__).parent
STEPS = ("Compiling the C for 64-bit", "Checking what's missing", "Compiling the game", "Linking", "Running it to see how far it goes")
CHECK_TOOLS = ("arm-gnu", "agbcc", "zig")
JOBS = 3
STARTS = ("AgbMain", "main", "Main", "agb_main", "GameMain")
SECTION = "__GDATA,__data"
WINDOW = 0x142000000  # the game's data and stack: no console address has this low half, wherever macOS slides the program
VECTOR = 0x03007FFC  # where the BIOS finds the interrupt handler
OWN_C = "port/native"  # the project's folder of C written for the port
FRAMEWORKS = ("CoreFoundation",)
TRIAL = 3600  # frames of the run that lists what is reached: a minute
TRIAL_SECONDS = 240
PROOF_FRAMES = TRIAL  # and of the console's run that records the calls saved attempts are compared on
# a button now and then, to get past a title screen
TRIAL_INPUT = ",".join(f"{at}:{button},{at + 8}:" for at, button in zip(range(240, TRIAL, 90), ["START", "A"] * TRIAL))

def target() -> str:
    """What the C is compiled for: a Mac like this one, and an Apple Silicon Mac when this isn't one (the check is the same)."""
    return "x86_64-macos" if sys.platform == "darwin" and platform.machine() == "x86_64" else "aarch64-macos"


def refusal() -> str | None:
    """Why this computer can't run the port (None: it can)."""
    return None if sys.platform == "darwin" else "The native port runs on macOS only so far. Its checks work here."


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
        text = source.portable(done.stdout)
        for name in file["own"] or ():
            if re.search(rf"\bstatic\b[^;{{}}()]*\b{re.escape(name)}\s*\(", text):  # or clang leaves it out
                text += f"\nstatic __typeof__({name}) {name} __attribute__((used));\n"
        src.write_text(text, encoding="utf-8")
        for packed in ([], ["-fpack-struct=4"]):  # agbcc aligns eight bytes to four (matched/pipeline.py says more)
            done = shared.clang([use["zig"], "cc", *shared.IR_FLAGS, "-fcommon", *packed, src, "-o", ir], src, folder, env)
            if done.returncode:
                message = shared.clang_error(done)
                out["kind"] = pc_compile.kind("error", message, None, False)
                raise lower.Refused("a current compiler refuses its C: " + message)
            module = lower.Module(ir.read_text(encoding="utf-8"), set(file["own"]) if file["own"] else None)
            if not any(re.search(r"\b(?:i64|double)\b", body) for body in module.types.named.values()):
                break
        if file["own"] and set(file["own"]) - module.own:
            raise lower.Refused("its C doesn't define it under its own name")
        out["facts"] = module.facts()
        if shared.falls_off(done):
            out["facts"]["falls_off"] = True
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
    header it compiles with) when it is matched and `why` when that C is known not to do; without a match, `attempts`, a list of
    {c, proven} to try in order, and `wrong` when a saved attempt was left out as behaving differently.
    `extra`: {file name: C} written for the port. `address(name)`, `next_after(address)`: the project's names. `image`: the ROM."""

    def __init__(self, functions: list[dict], extra: dict[str, str], address, next_after, image: bytes):
        self.functions, self.extra, self.address, self.next_after, self.image = functions, extra, address, next_after, image


def guessable(code: bytes) -> bool:
    """Whether a function without a match may use a saved attempt: not SDK library code, which has its stand-in or its stop."""
    return not (code and identify(code))


def short_calls(facts: dict, place: Placement, stems) -> dict[str, str]:
    """{file: why} for the files among `stems` whose C doesn't say all their instructions do: one that can end without
    returning a value (matched/pipeline.py, `falls_off`), or calls a function with C passing fewer arguments than it takes.
    On the console the others are whatever the registers hold there, which no C states, so such a function runs as C made from its
    own instructions. (A game's `updateScrollingLayer(layer)` took its scroll step from r1 and r2; run from C the
    background drifted from the first frame it moved.)"""
    found = {}
    for stem in stems:
        if facts.get(stem, {}).get("falls_off"):
            found[stem] = shared.FALLS_OFF
            continue
        for name, passed in facts.get(stem, {}).get("sites", ()):
            takes = place.signatures.get(place.canonical(name), {}).get("params", ())
            if "..." not in takes and passed < len(takes):
                found[stem] = f"it calls {name} with fewer arguments than it takes, which only its instructions say"
                break
    return found


def check(project: Project, out: Path, *, log=print, stop=lambda: False, step=lambda phase, done=None, total=None: None):
    """Compile all of the C and place what it names: (the report's counts, Placement, the files the game needs, the files)."""
    objects = Path(out) / "o"
    objects.mkdir(parents=True, exist_ok=True)
    use, env = tools(log), _environment(Path(out))
    files = [{"stem": f"port_{re.sub(r'[^A-Za-z0-9_]', '_', Path(n).stem)}", "c": c, "own": None, "name": n} for n, c in sorted(project.extra.items())]
    files += [{"stem": f"{f['vram']:08x}", "c": f["c"], "own": [f["name"]], "name": f["name"]} for f in project.functions if f.get("c") and "why" not in f]
    if not files:
        raise BuildError("No function is matched yet, so there is no C to compile.")
    guessed = [{"stem": f"{f['vram']:08x}", "own": [f["name"]], "name": f["name"], "choices": f["attempts"]}
               for f in project.functions if f.get("attempts") and not f.get("c") and guessable(f["code"])]
    files += guessed

    def made(f, skip=0):
        if "choices" not in f:
            return compile_file(f, objects, use, env)
        first = None
        for n, choice in enumerate(f["choices"][skip:], skip):
            r = compile_file({**f, "c": choice["c"]}, objects, use, env)
            if "facts" in r:
                return {**r, "proven": choice["proven"], "choice": n}
            first = first or r
        return first

    results = _each(files, made, step, STEPS[0], stop)
    step(STEPS[1])
    facts, failed, proven, unusable = {}, {}, {}, {}
    taken: dict[str, tuple[dict, int]] = {}  # stem -> (the file, which saved attempt of it is in)
    for i, f in enumerate(files):
        r = results[i]
        if "facts" in r:
            facts[f["stem"]] = r["facts"]
            if "choices" in f:
                proven[f["stem"]] = r["proven"]
                taken[f["stem"]] = f, r["choice"]
        elif "choices" in f:
            unusable[f["name"]] = "no saved attempt of it compiles for 64-bit (" + r["why"] + ")"
        else:
            failed[f["name"]] = r
    # C written for the port stands in for the function's own
    own = {n for f in files if f["own"] is None and f["stem"] in facts for n in facts[f["stem"]]["defines"]}
    for f in files:
        if f["own"] and f["own"][0] in own:
            facts.pop(f["stem"], None)
            failed.pop(f["name"], None)
    for f in files:
        if f.get("choices") and f["name"] in own:
            proven.pop(f["stem"], None)
    functions = [{**f, "why": failed[f["name"]]["why"]} if f["name"] in failed else f for f in project.functions]
    if broken := [n for n in project.extra if n in failed]:
        raise BuildError(f"{OWN_C}/{broken[0]} doesn't compile: {failed[broken[0]]['why']}")
    written = {f["stem"] for f in files if f["own"] is None}
    byvram = {f"{f['vram']:08x}": f["name"] for f in functions}
    kept: set[str] = set()  # files with a short call that keep their C
    while True:  # leave out the attempts that disagree with the matched C, then place again
        functions = [{**f, "guess_why": unusable[f["name"]]} if f["name"] in unusable else f for f in functions]
        place = Placement(facts, functions, project.address, project.next_after, project.image, guesses=set(proven), written=written)
        if not place.rejected:
            matched = [f["stem"] for f in files if f["own"] and "choices" not in f and f["stem"] not in kept]
            if not (short := short_calls(facts, place, matched)):
                break
            set_aside = {stem: facts.pop(stem) for stem in short}
            trial = [{**f, "why": short[stem]} if (stem := f"{f['vram']:08x}") in short and f["name"] == byvram[stem] else f
                     for f in functions]
            refused = Placement(facts, trial, project.address, project.next_after, project.image, guesses=set(proven),
                                written=written).translation.refused
            for stem in short:
                if byvram[stem] in refused:  # its instructions can't be translated: its C is what there is
                    facts[stem] = set_aside[stem]
                    kept.add(stem)
                    trial = [f if f["name"] != byvram[stem] else {k: v for k, v in f.items() if k != "why"} for f in trial]
            functions = trial
            continue
        for stem, why in place.rejected.items():
            f, n = taken[stem]
            r = made(f, n + 1) if n + 1 < len(f["choices"]) else None
            if r and "facts" in r:  # another saved attempt of it may agree
                facts[stem], proven[stem], taken[stem] = r["facts"], r["proven"], (f, r["choice"])
                continue
            unusable[byvram[stem]] = why
            facts.pop(stem, None)
            proven.pop(stem, None)
    starts = next((n for n in STARTS if n in place.byname or n in place.home), None)
    if starts is None and (at := entered(project.image)) and (main := place.at.get(at & ~1)):
        starts = main["name"]
    begins = place.byname.get(starts) if starts else None
    roots, table = [starts] if starts else [], None
    if begins and emulator.installed() is not None:
        memory = start_file(project, begins, Path(out), use)
        handler = first_handler(memory, project)
        if handler is None or handler not in place.home:
            table = handler_table(memory, project.image)
        if table:
            roots += tabled(table, memory, project.image, place)
        elif handler:
            roots.append(handler)
    needed = place.needed(roots or sorted(place.home))  # (no start: all of the C there is)
    return {"files": files, "failed": failed, "own": sorted(own), "start": starts, "proven": proven, "table": table}, place, needed, use, env


def _reached(place: Placement, needed: set[str]) -> set[str]:
    """The functions the needed files call."""
    return {place.canonical(n) for file in needed for n in place.files[file]["calls"]}


def _sources(project: Project, found: dict, place: Placement) -> dict:
    """How many functions run from matched C, from a saved attempt proven to behave the same, and from one not proven."""
    proven = found["proven"]
    guesses = [bool(proven[s]) for s in proven if s in place.files]
    return {"matched": sum(1 for f in found["files"] if f["own"] and "choices" not in f and f["stem"] in place.files),
            "proven": sum(guesses), "unproven": len(guesses) - sum(guesses),
            "translated": len(place.translation.translated), "written": sum(1 for f in project.functions if f["name"] in found["own"]),
            "wrong": sum(1 for f in project.functions if f.get("wrong"))}


def handler_table(memory: bytes, image: bytes) -> dispatch.Table | None:
    """What the interrupt handler the start-up code set does, when it is ARM code this can follow."""
    address = int.from_bytes(emulator.read(memory, VECTOR, 4), "little")
    if address & 1:
        return None
    if address >> 24 in (2, 3):  # copied to RAM: find its first instructions in the ROM
        found = image.find(emulator.read(memory, address, 64))
        if found < 0:
            return None
        address = ROM + found
    return dispatch.analyse(image, address) if ROM <= address < ROM + len(image) else None


def tabled(table: dispatch.Table, memory: bytes, image: bytes, place: Placement) -> list[str]:
    """The functions the handler's table already holds when the game starts: nothing in the C need name them."""
    found = []
    for slot in sorted(set(table.slots) - {0}):
        data = image[slot - ROM:slot - ROM + 4] if ROM <= slot < ROM + len(image) else emulator.read(memory, slot, 4)
        value = int.from_bytes(data, "little")
        if f := place.at.get(value & ~1):
            found.append(f["name"])
    return found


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
    stands = sorted({(n, how[1]) for n, how in place.supplied.items() if how[0] == "standin" and n in _reached(place, needed)})
    link = {"stand_ins": [{"name": n, "what": f"{library}: {STAND_INS[library][1]}"} for n, library in stands],
            "handler": "the port's own, from what the start-up code's handler does" if found["table"] else "",
            "c": _sources(project, found, place),
            "functions": len(place.files), "unread": len(refused), "zeroed": 0, "undefined": len(wanted) + (0 if found["start"] else 1),
            "provided": len(place.supplied), "groups": groups, "duplicates": [], "needed": len(needed), "start": found["start"],
            "missing": [{"name": n, "kind": m["kind"], "why": m["why"], "users": len(m["users"]), "example": min(m["users"])}
                        for n, m in sorted(wanted.items(), key=lambda x: (-len(x[1]["users"]), x[0]))]}
    if not found["start"]:
        link["missing"].insert(0, {"name": STARTS[0], "kind": "address", "users": 0, "example": "",
                                   "why": "where the game's C starts isn't known: name that function AgbMain or main"})
    return {"pc": pc, "link": link,
            "data": {"console": sum(v.startswith("inttoptr") for v in place.values.values()), "own": len(place.free)}}


# ---- the tables the hardware layer reads ----

_REGISTER = {"i8": "uint8_t", "i16": "uint16_t", "i32": "u32", "i64": "u64", "float": "float", "double": "double", "ptr": "u64"}


def raw(name: str, signature: dict | None) -> str:
    """What translated assembly calls for a function that isn't: its registers and stack words as the arguments the C declares, and r0
    (and r1, for eight bytes) as it returns."""
    head = f"static void raw__{name}(struct port_regs *g)"
    if signature is None:  # a stub, or what the port supplies: four registers' words
        return f"{head} {{ g->r[0] = (u32)game__{name}(g->r[0], g->r[1], g->r[2], g->r[3]); }}"
    if any(p not in _REGISTER for p in signature["params"]) or signature["returns"] not in {*_REGISTER, "void"}:
        return f"{head} {{ (void)g; port_unlike({json.dumps(name)}); }}"
    out, passed, kinds, at = [], [], [], 0
    word = lambda n: f"g->r[{n}]" if n < 4 else f"(u32)port_load(g->r[13] + {4 * (n - 4)}u, 4)"  # noqa: E731
    for n, (kind, extension) in enumerate(zip(signature["params"], signature["extends"])):
        c = _REGISTER[kind].removeprefix("u" if extension.startswith("signext") else "\0")
        kinds.append(c)
        if kind in ("i64", "double"):  # (agbcc keeps a double's high word first)
            low, high = (word(at + 1), word(at)) if kind == "double" else (word(at), word(at + 1))
            out.append(f"union {{ u64 bits; {c} v; }} a{n} = {{{low} | (u64){high} << 32}};")
            passed.append(f"a{n}.v")
        elif kind == "float":
            out.append(f"union {{ u32 bits; float v; }} a{n} = {{{word(at)}}};")
            passed.append(f"a{n}.v")
        else:
            passed.append(f"port_whole({word(at)})" if kind == "ptr" else f"({c}){word(at)}")
        at += 2 if kind in ("i64", "double") else 1
    returns = signature["returns"]
    c = "void" if returns == "void" else _REGISTER[returns].removeprefix("u" if signature["returned"].startswith("signext") else "\0")
    call = f"(({c} (*)({', '.join(kinds) or 'void'}))game__{name})({', '.join(passed)});"
    if returns == "void":
        out.append(call)
    elif returns in ("i64", "double", "float"):
        halves = "g->r[0] = (u32)(w.bits >> 32), g->r[1] = (u32)w.bits;" if returns == "double" else "g->r[0] = (u32)w.bits, g->r[1] = (u32)(w.bits >> 32);"
        out.append(f"union {{ u64 bits; {c} v; }} w = {{0}}; w.v = {call} " + (halves if returns != "float" else "g->r[0] = (u32)w.bits;"))
    else:
        out.append(f"g->r[0] = (u32){call}")
    return f"{head} {{ {' '.join(out)} }}"


def tables(place: Placement, linked: set[str], project: Project, start: str, table: dispatch.Table | None = None) -> str:
    """tables.c: the functions by address, how translated assembly calls each, what the port supplies itself, the stubs for what nothing
    does, data only C that isn't linked defines, and the interrupt handler's table."""
    rows, supplied, stubs, declared, raws = [], [], {}, [], {}

    def stub(name: str) -> None:
        stubs[name] = f"u64 game__{name}(u64 a, u64 b, u64 c, u64 d) {{ (void)a, (void)b, (void)c, (void)d; port_missing({json.dumps(name)}, __builtin_return_address(0)); return 0; }}"
        raws[name] = raw(name, None)

    for name, how in sorted(place.supplied.items()):
        if name not in place.byname:  # the compiler's own (place.BUILTINS): no address, so only C calls it
            supplied.append(f"u64 game__{name}(u64 a, u64 b, u64 c, u64 d) {{ u64 r[4] = {{a, b, c, d}}; return port_rt_{how[1]}(r); }}")
    for f in sorted(project.functions, key=lambda f: f["vram"]):
        name = f["name"]
        if place.at.get(f["vram"]) is not f and place.at[f["vram"]]["name"] != name:
            continue
        if place.in_words(name):
            declared.append(f"extern void game__{name}(void), raw__{name}(struct port_regs *);")
        elif name in place.supplied:
            how = place.supplied[name]
            body, result = [], "r[0]"
            if how[0] == "bios":
                for one in how[1]:
                    body.append(f"r[{one[1]}] = {one[2]};" if one[0] == "set" else f"port_swi({one[1]}, r);" if one[0] == "swi" else "r[0] = r[1];")
            elif how[0] == "runtime":
                body.append(f"r[0] = port_rt_{how[1]}(r);")
            elif how[0] == "standin":
                if runtime := STAND_INS[how[1]][0]:
                    body.append(f"r[0] = port_rt_{runtime}(r);")
                else:
                    result = "0"
            supplied.append(f"u64 game__{name}(u64 a, u64 b, u64 c, u64 d) {{ u64 r[4] = {{a, b, c, d}}; (void)r; {' '.join(body)} return {result}; }}")
            raws[name] = raw(name, None) if how[0] != "bios" else (  # (a division leaves three results)
                f"static void raw__{name}(struct port_regs *g) {{ u64 r[4] = {{g->r[0], g->r[1], g->r[2], g->r[3]}}; {' '.join(body)} "
                f"for (int i = 0; i < 4; i++) g->r[i] = (u32)r[i]; }}")
        elif place.home.get(name) in linked:
            declared.append(f"extern void game__{name}(void);")
            raws[name] = raw(name, place.signatures[name])
        else:
            stub(name)
        code = place.at[f["vram"]]["code"]
        offset = project.image.find(code) if not ROM <= f["vram"] < ROM + len(project.image) else f["vram"] - ROM
        rows.append((f["vram"], f'{{0x{f["vram"]:08x}u, {len(code)}u, 0x{max(offset, 0):x}u, (void *)game__{name}, raw__{name}, {json.dumps(name)}}},'))
    for name, at in place.synthetic.items():
        if place.home[name] in linked:
            declared.append(f"extern void game__{name}(void);")
            raws[name] = raw(name, place.signatures[name])
            rows.append((at, f'{{0x{at:08x}u, 0, 0, (void *)game__{name}, raw__{name}, {json.dumps(name)}}},'))
    # what linked C calls and nothing defines: a function left out, or a name with none
    for file in linked:
        for n in place.files[file]["calls"]:
            name = place.canonical(n)
            if name not in place.supplied and place.home.get(name) not in linked and name not in stubs:
                stub(name)
    if start not in place.supplied and place.home.get(start) not in linked and start not in stubs:
        stub(start)
    irqs = "const struct port_irqs port_irqs = {0};"
    if table:
        rows = [r for r in rows if r[0] != table.address]
        rows.append((table.address, f'{{0x{table.address:08x}u, {table.size}u, 0x{table.address - ROM:x}u, (void *)port_dispatch, 0, '
                                    '"the start-up code\'s interrupt handler"},'))
        values = lambda items: "{" + ",".join(f"{v}u" for v in items) + "}"  # noqa: E731
        irqs = (f"const struct port_irqs port_irqs = {{{len(table.order)}u, {int(table.clears_all)}u, {values(table.slots)}, "
                f"{values(table.notes)}, {values(table.order)}}};")
    made = {n for f in linked for n, d in place.files[f]["data"].items() if d["how"] != "needs"}
    room = [f"OWN unsigned char game__{n}[{size}] = {{0}};" for n, size in sorted(place.free.items()) if n not in made]
    # assembly names a function by the raw__ in this file or, for assembly, its own
    called = {n for used in place.translation.uses.values() for n in used}
    return "\n".join([
        '#include "runtime.h"', f'#define OWN __attribute__((section("{SECTION}"), aligned(8)))',
        "static inline u64 port_whole(u32 a) { return a - port_low < port_size ? port_base + (a - port_low) : a; }", *declared, *supplied, *stubs.values(),
        *(text.removeprefix("static ") if name in called else text for name, text in raws.items()),
        "const struct port_function port_functions[] = {", *(row for _, row in sorted(rows)), "{0}};",
        f"const u32 port_function_count = {len(rows)};", irqs, *room,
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


def trial(out: Path, image: bytes, frames: int = TRIAL, stop=lambda: False) -> dict:
    """Run the program with no window, going on past each function that isn't there: {"frames", "stops": [{name, caller,
    frame}] in the order reached, "crash": the function it crashed in, "ended": why it ended}. Only the first stop is what a
    real game meets; after it the game isn't doing what the original does, so the rest is a guide."""
    out = Path(out)
    with tempfile.TemporaryDirectory(prefix="native-trial-", dir=out) as tmp:
        rom, saved, printed = (Path(tmp) / name for name in ("rom.gba", "game.sav", "printed"))
        rom.write_bytes(image)
        if (out / "game.sav").is_file():  # a copy: what the run saves isn't the player's
            shutil.copyfile(out / "game.sav", saved)
        argv = ["nice", "-n", "10", str(program(out)), str(rom), "--frames", str(frames), "--input", TRIAL_INPUT, "--survey", "1",
                "--save", str(saved)]
        with open(printed, "wb") as sink:
            proc = subprocess.Popen(limits.capped(argv), cwd=tmp, stdout=sink, stderr=subprocess.STDOUT)
        until, code = time.monotonic() + TRIAL_SECONDS, None
        try:
            while code is None and time.monotonic() < until:
                if stop():
                    raise BuildError("Stopped.")
                try:
                    code = proc.wait(0.3)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        text = printed.read_text(encoding="utf-8", errors="replace")
    found = {"frames": 0, "stops": [], "crash": None, "ended": ""}
    for line in text.splitlines():
        kind, _, rest = line.partition(" ")
        words_ = rest.split()
        if kind == "reached" and len(words_) == 3:
            found["stops"].append({"name": words_[0], "caller": words_[1], "frame": int(words_[2])})
            found["frames"] = max(found["frames"], int(words_[2]))
        elif kind == "crashed" and len(words_) == 2:
            found["crash"], found["frames"] = words_[0], max(found["frames"], int(words_[1]))
        elif kind == "stopped" and words_:
            found["frames"], found["ended"] = int(words_[0]), f"ran all {int(words_[0]):,} frames"
        elif kind == "error":
            found["ended"] = rest
    if not found["ended"]:
        found["ended"] = "it didn't finish in four minutes" if code is None else f"it ended with status {code}"
    return found


def placeable(files: dict, needed: set, lacking: set) -> tuple[set, dict]:
    """(the files that can be linked, {a needed file left out: the names it uses that nothing can place}). A name counts
    whether the file reads it or calls it: a needed file left out for a call alone had no name to report, and Compile for
    PC ended in an IndexError."""
    uses = {f: lacking & {*facts["data"], *facts["calls"]} for f, facts in files.items()}
    return {f for f, names in uses.items() if not names}, {f: sorted(uses[f]) for f in needed if uses[f]}


def build(project: Project, out: Path, *, window: bool = False, log=print, stop=lambda: False,
          step=lambda phase, done=None, total=None: None, tried: bool = True) -> dict:
    """The check and, when this computer can run it, the program with no window (`window`: the window's too): the report, with
    "linked". `tried`: then run it once to list what it reaches that isn't there."""
    out = Path(out)
    found, place, needed, use, env = check(project, out, log=log, stop=stop, step=step)
    result = report(project, found, place, needed)
    result["linked"] = False
    if refusal() or not found["start"] or emulator.installed() is None:
        return result
    lacking = {n for n, m in place.missing.items() if m["kind"] == "address" and n not in place.byname}
    linked, unplaced = placeable(place.files, needed, lacking)
    costs = {f["name"]: shared.original_cost(f["code"], f["thumb"]) for f in project.functions if f["name"] in place.home and f["code"]}
    objects = out / "o"
    probe = objects / "computer.c"
    probe.write_text("int computer;\n", encoding="utf-8")
    done = _run([use["zig"], "cc", "-target", target(), "-S", "-emit-llvm", probe, "-o", probe.with_suffix(".ll")], objects, env)
    if done.returncode:
        raise BuildError(f"The compiler doesn't make code for this computer: {_first_error(done.stderr)}")
    heads = [x for x in probe.with_suffix(".ll").read_text(encoding="utf-8").split("\n") if x.startswith(("target datalayout", "target triple"))]

    def compile_one(stem: str):
        ir, lowered, obj = objects / f"{stem}.ll", objects / f"{stem}.native.ll", objects / f"{stem}.o"
        module = lower.Module(ir.read_text(encoding="utf-8"), set(place.files[stem]["defines"]))
        cost = {n: (costs[n][0], -float(costs[n][1])) for n in place.files[stem]["defines"] if n in costs}
        try:
            text = module.lower(place, cost, SECTION, heads)
        except lower.Refused as why:
            return stem, str(why)
        except (ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
            return stem, f"its compiled form couldn't be read ({type(error).__name__}: {error})"
        key = wasm_build._digest(text, use["key"])
        if not wasm_build._fresh(obj, key):
            lowered.write_text(text, encoding="utf-8")
            done = _run([use["zig"], "cc", "-target", target(), "-O2", "-fno-optimize-sibling-calls", "-fno-sanitize=all", "-Wno-everything", "-c", lowered, "-o", obj], objects, env)
            if done.returncode:
                return stem, "its lowered form doesn't compile: " + _first_error(done.stderr)
            wasm_build._stamp(obj, key)
        return stem, None

    def compile_assembly(_):
        src, obj = objects / "assembly.c", objects / "assembly.o"
        text = place.translation.source()
        key = wasm_build._digest(text, (HERE / "runtime.h").read_text(encoding="utf-8"), use["key"])
        if not wasm_build._fresh(obj, key):
            src.write_text(text, encoding="utf-8")
            done = _run([use["zig"], "cc", "-target", target(), "-O2", "-fno-optimize-sibling-calls", "-fno-sanitize=all", "-fno-strict-aliasing",
                         "-fwrapv", "-Wno-everything", "-I", HERE, "-c", src, "-o", obj], objects, env)
            if done.returncode:
                raise BuildError("The game's translated assembly doesn't compile: " + _first_error(done.stderr))
            wasm_build._stamp(obj, key)
        return "assembly", None

    made = _each([*sorted(linked), None], lambda stem: compile_one(stem) if stem else compile_assembly(stem), step, STEPS[2], stop)
    bad = {stem: why for stem, why in made.values() if why}
    linked -= set(bad)
    bad |= {stem: f"it uses {names[0]}, which the port can't place" for stem, names in unplaced.items()}
    if bad := {s: w for s, w in bad.items() if place.files[s]["defines"]}:
        names = {stem: place.files[stem]["defines"][0] for stem in bad}
        result["link"]["undefined"] += len(bad)
        result["link"]["missing"] += [{"name": names[s], "kind": "refused", "why": w, "users": 1, "example": ""} for s, w in sorted(bad.items())]
        result["link"]["groups"].append({"kind": "refused", "about": GROUPS["refused"], "symbols": len(bad), "examples": sorted(names.values())[:12],
                                         "users": len(bad)})
    step(STEPS[3])
    (out / "tables.c").write_text(tables(place, linked, project, found["start"], found["table"]), encoding="utf-8")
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
    listed.write_text("\n".join(f'"{objects / f"{s}.o"}"' for s in sorted({*linked, "assembly"})), encoding="utf-8")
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
    if tried:
        step(STEPS[4])
        result["trial"] = trial(out, project.image, stop=stop)
    return result
