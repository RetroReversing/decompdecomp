"""Build a GBA game's matched C into the library gba-recomp plays (consoles/gba/matched).

Each function on its own, so one that can't be built costs only itself:
1. its C with the shared header, preprocessed as agbcc's builds do (the Arm GNU preprocessor), made ready for clang (source.py);
2. compiled by the pinned Zig's clang to wasm32 LLVM IR, unoptimised, and lowered to the machine's terms (lower.py);
3. compiled to a WebAssembly object.
Then all of them: linked into one module, translated to C by wasm2c, its memory pointed at the machine's bus, and compiled
with runtime.c into one library by this computer's compiler.

Every file keeps the hash of what it was made from beside it (`.key`), so a rebuild redoes only what changed.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .... import limits, toolchains
from ....port.wasm import build as wasm_build  # (as a module: it imports the consoles, so it may be half loaded here)
from . import abi, lower, placed, rom_code, source

HERE = Path(__file__).parent
STEPS = ("Compiling the matched C", "Linking", "Translating to C (wasm2c)", "Building the library")
TOOLS = ("arm-gnu", "agbcc", "zig", "wabt")
JOBS = 4  # compiles at once: the user's helpers go on working
CLANG = ["-target", "wasm32-freestanding"]
IR_FLAGS = [*CLANG, "-x", "c", "-std=gnu89", "-O0", "-g0", "-fno-sanitize=all", "-ffreestanding", "-fno-builtin", "-funsigned-char", "-fbracket-depth=2048",
            "-fno-strict-aliasing", "-fwrapv", "-fno-delete-null-pointer-checks", "-ftrivial-auto-var-init=zero", "-Wno-everything", "-Wreturn-type",
            "-Wno-error=implicit-function-declaration", "-Wno-error=int-conversion", "-Wno-error=incompatible-pointer-types",
            "-fdiagnostics-print-source-range-info", "-Xclang", "-disable-O0-optnone", "-S", "-emit-llvm"]
# (no switch lookup tables: they are data of the module's own, which would be written into a memory the machine doesn't
# give it, so a game whose C has such a switch crashed as its library was loaded)
OBJECT_FLAGS = [*CLANG, "-mcpu=mvp+nontrapping_fptoint+sign_ext", "-O2", "-mllvm", "-switch-to-lookup=false", "-Wno-everything", "-c"]
LINK_FLAGS = ["--no-check-features", "--no-entry", "--allow-undefined", "--import-memory", "--export=__stack_pointer",
              "-z", "stack-size=65536"]


class BuildError(RuntimeError):
    pass


def _run(argv, cwd: Path, env=None, timeout: float = 900, stop=None) -> subprocess.CompletedProcess:
    """Run a tool to its end. With `stop`, Stop ends the tool and what it started at once: the ROM's translation is files of
    17 MB, each minutes of compiling on a busy computer, and Stop used to wait for the ones already begun."""
    argv = [str(a) for a in argv]
    if os.name != "nt":
        argv = ["nice", "-n", "10", *argv]
    how = dict(cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace")
    if stop is None:
        return subprocess.run(limits.capped(argv), capture_output=True, timeout=timeout, **how)
    proc = subprocess.Popen(limits.capped(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=os.name != "nt",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **how)
    limits.attach_job(proc)
    until = time.monotonic() + timeout
    try:
        while not stop():
            try:
                out, errors = proc.communicate(timeout=0.3)
                return subprocess.CompletedProcess(argv, proc.returncode, out, errors)
            except subprocess.TimeoutExpired:
                if time.monotonic() > until:
                    raise BuildError(f"{Path(argv[-1]).name} took more than {timeout / 60:.0f} minutes and was ended.") from None
        raise BuildError("Stopped.")
    finally:
        if proc.returncode is None:
            limits.stop_group(proc)
            proc.communicate()


def _first_error(text: str) -> str:
    line = next((x for x in text.splitlines() if " error: " in x), (text.strip().splitlines() or ["no message"])[-1])
    return re.sub(r"^.*? error: ", "", line)[:200]


def guard_hash(code: bytes) -> int:
    """gba-recomp's hash of code in RAM (capi.rs, rt_guard): FNV-1a, but with a multiplier of its own."""
    h = 0xCBF29CE484222325
    for b in code:
        h = (h ^ b) * 0x1000001B3 & 0xFFFFFFFFFFFFFFFF
    return h


def _entry(f: dict) -> str:
    """What names a function's entry in the module: its address, and which one when several share it (overlays)."""
    return f"{f['vram']:08x}" + (f"_{f['copy']}" if f.get("copy") else "")


def _table_row(f: dict) -> str:
    in_rom = 8 <= f["vram"] >> 24 < 14
    length, checked = (0, 0) if in_rom else (len(f["code"]), guard_hash(f["code"]))
    return (f'{{0x{f["vram"] | int(f["thumb"]):08x}u, {length}u, 0x{checked:x}ull, {json.dumps(f["name"])}, '
            f'w2c_game_gba_entry_{_entry(f)}}},\n')


def _rest_row(f: dict) -> str:
    """A function as runtime.c counts it when the ROM's code runs it."""
    length, checked = (0, 0) if 8 <= f["vram"] >> 24 < 14 else (len(f["code"]), guard_hash(f["code"]))
    return f'{{0x{f["vram"] | int(f["thumb"]):08x}u, {length}u, 0x{checked:x}ull, {json.dumps(f["name"])}}},\n'


def original_cost(code: bytes, thumb: bool) -> tuple[int, int]:
    """About how many cycles a function's instructions take from ROM, once each, as gba-recomp counts them (machine.rs,
    instr_cost): (what runs once whatever it does: its saved registers, its return and its literals, which agbcc loads ahead of
    a loop; the rest). Its literal pool isn't code."""
    once = rest = 0
    if not thumb:
        for i in range(0, len(code) - 3, 4):
            op = int.from_bytes(code[i:i + 4], "little")
            if (op >> 25) & 7 == 4:  # ldm, stm
                cost = 5 + bin(op & 0xFFFF).count("1")
                once, rest = (once + cost, rest) if (op >> 16) & 15 == 13 else (once, rest + cost)
            else:
                rest += 6 if (op >> 26) & 3 == 1 or (op >> 25) & 7 == 5 else 4
        return once, rest
    pool = set()
    for i in range(0, len(code) - 1, 2):
        if i in pool:
            continue
        op = int.from_bytes(code[i:i + 2], "little")
        top = op >> 12
        if op >> 11 == 9:  # ldr rN, [pc, #n]
            at = ((i + 4) & ~3) + (op & 0xFF) * 4
            pool |= {at, at + 2}
            once += 4
        elif top == 11 and op & 0x600 == 0x400:  # push, pop
            once += 3 + bin(op & 0x1FF).count("1")
        elif op >> 8 in (0x47, 0xB0):  # bx, add sp
            once += 4
        elif top == 12:
            rest += 3 + bin(op & 0xFF).count("1")
        else:
            rest += 4 if 5 <= top <= 9 or top >= 13 else 2
    return once, rest


class Rom:
    """Where the ROM holds some bytes: a function's own strings and tables, which its C defines again."""

    def __init__(self, image: bytes, base: int = 0x08000000):
        self.image, self.base = image, base

    def finder(self, code: bytes):
        """find(data, align) for the function with this code: the copy its own instructions point at, else the first."""
        named = {int.from_bytes(code[i:i + 4], "little") - self.base for i in range(0, len(code) - 3, 4)}

        def find(data: bytes, align: int, near=(), only: bool = False) -> int | None:
            if not data:
                return self.base
            preferred = [a - self.base for a in near]
            for at in [*preferred, *([] if only else sorted(named))]:
                if 0 <= at < len(self.image) and at % align == 0 and self.image.startswith(data, at):
                    return self.base + at
            if only:
                return None
            at = self.image.find(data)
            while at >= 0 and at % align:
                at = self.image.find(data, at + 1)
            return None if at < 0 else self.base + at

        return find


def clang(command: list, src: Path, folder: Path, env: dict):
    """Run `command`, clang compiling `src`, rewriting the assigned-to casts it refuses (source.py); the last run.
    The native port's compile (../native/pipeline.py) goes through here too."""
    for _ in range(10):
        done = _run(command, folder, env)
        if not done.returncode:
            return done
        new = source.lvalue_casts(src.read_text(encoding="utf-8"), done.stderr)
        if new is None:
            break
        src.write_text(new, encoding="utf-8")
    return done


def clang_error(done) -> str:
    """The first error of a failed `clang`."""
    error = _first_error(done.stderr)
    if "array size is negative" in error:  # (the check a rewritten cast carries)
        return "it assigns to a cast of another size or kind, which only the old compiler gives a meaning"
    return error


FALLS_OFF = ("it can end without returning a value: the original hands its caller whatever the register holds, which only "
             "its instructions say")


def falls_off(done) -> bool:
    """Whether `clang` saw a way out of a function that returns a value without one. agbcc leaves r0 as it was, and a
    caller may read it; a current compiler hands back anything. (A game's `objHandleTrigger` told its caller to go on
    that way: run from C, the first level broke at the first trigger the player touched.)"""
    return bool(re.search(r"\[-W(?:[\w-]+,)*return-(?:type|mismatch)\]", done.stderr))


def _ir(src: Path, ir: Path, folder: Path, tools: dict, env: dict, extra=()):
    """clang's IR of a function's prepared source; returns the run."""
    done = clang([tools["zig"], "cc", *IR_FLAGS, *extra, src, "-o", ir], src, folder, env)
    if done.returncode:
        raise lower.Refused("a current compiler refuses its C: " + clang_error(done))
    return done


def _records(src: Path, folder: Path, tools: dict, env: dict) -> dict:
    """The function's record layouts, as clang lays them out (abi.records)."""
    spare = src.with_suffix(".records.ll")
    try:
        # an unused name of its own each time: Zig's cache answers a compile it has done with no output
        return abi.records(_ir(src, spare, folder, tools, env,
                               ["-Xclang", "-fdump-record-layouts", f"-DDECOMP_LAYOUTS_{time.time_ns()}"]).stdout)
    finally:
        spare.unlink(missing_ok=True)


def compile_function(fn: dict, folder: Path, tools: dict, address, thumb, rom: Rom, env: dict) -> dict:
    """One function's object: {"object", "calls", "signature"} or {"why"}. `fn`: name, vram, size, code, thumb and c (its
    source with the header it compiles with); "id" where several share an address, "convention" (abi.rule) and "matched"
    (), which compiles it as it was matched: (object, the project's symbols, a reader of the ROM)."""
    stem = fn.get("id") or f"{fn['vram']:08x}"
    src, record, obj = folder / f"{stem}.c", folder / f"{stem}.json", folder / f"{stem}.o"
    used = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
    # the names it uses are part of what it is made from: a symbol that moved places it again
    now = {n: address(n) for n in used.get("names", {})}
    made_from = (fn["c"], fn["name"], fn["vram"], fn["thumb"], fn["code"], fn.get("convention") or "", tools["key"])
    key = wasm_build._digest(*made_from, json.dumps(now, sort_keys=True))
    if wasm_build._fresh(record, key) and ("why" in used or obj.is_file()):
        return used
    out: dict = {"names": {}}
    asked = []  # whether where its data is was asked: that answer also depends on symbols nothing here records

    def known(name):
        out["names"][name] = address(name)
        return out["names"][name]

    def where() -> dict:
        asked.append(True)
        compiled, symbols, read = fn["matched"]()
        target = placed.arm.ArmTarget(fn["name"], fn["vram"], fn["code"], fn["thumb"])
        return placed.places(compiled, fn["name"], target, symbols, read)

    try:
        src.write_text(fn["c"], encoding="utf-8")
        done = _run([tools["cpp"], "-nostdinc", "-undef", "-P", "-I", tools["agbcc"] / "include", src], folder)
        if done.returncode:
            raise lower.Refused("its C doesn't preprocess: " + _first_error(done.stderr))
        if why := source.refusal(done.stdout):
            raise lower.Refused(why)
        text = source.portable(done.stdout)
        if re.search(rf"\bstatic\b[^;{{}}()]*\b{re.escape(fn['name'])}\s*\(", text):  # or clang leaves it out
            text += f"\nstatic __typeof__({fn['name']}) {fn['name']} __attribute__((used));\n"
        src.write_text(text, encoding="utf-8")
        ir = folder / f"{stem}.ll"

        def lowered(extra=()):
            if falls_off(_ir(src, ir, folder, tools, env, extra)):
                out["falls_off"] = True
            work = lower.Function(ir.read_text(encoding="utf-8"), fn["name"], fn["vram"],
                                  original_cost(fn["code"], fn["thumb"]), known, thumb, rom.finder(fn["code"]),
                                  placed=where if fn.get("matched") else None,
                                  records=lambda: _records(src, folder, tools, env), convention=fn.get("convention"),
                                  packed=bool(extra), entry_name=_entry(fn), code=fn["code"])
            try:
                return work, work.lower()
            except (ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
                if isinstance(error, lower.Refused):
                    raise
                raise lower.Refused(f"its compiled form couldn't be read ({type(error).__name__}: {error})") from error

        try:
            work, module = lowered()
        except lower.NeedsPacking as why:
            # -fpack-struct aligns every field to 4 at most, as agbcc does; clang would also pack bit-fields together
            if any(_has_bits(m) for m in _records(src, folder, tools, env).values()):
                raise lower.Refused(f"{why}, beside bit-fields") from why
            work, module = lowered(["-fpack-struct=4"])
            if (any(re.fullmatch(r"<?\{\s*(?:i64|double)\s*\}>?", body) for body in work.types.named.values())
                    and re.search(r"\b(?:define|call)\b[^@\n]*\b(?:i64|double) @", work.text)):
                raise lower.Refused("it may return a struct of one 8-byte field, which agbcc returns through memory")
        ir.write_text(module, encoding="utf-8")
        done = _run([tools["zig"], "cc", *OBJECT_FLAGS, ir, "-o", obj], folder, env)
        if done.returncode:
            raise lower.Refused("its lowered form doesn't compile: " + _first_error(done.stderr))
        returns = work.signature["returns"]
        returns = "void" if re.search(r"\bvoid\s*$", returns) else returns.split()[-1]
        for p in work.signature["params"]:
            if p["sret"] and work.in_register(p["sret"]):  # a struct in r0 is a result all the same
                returns = {1: "i8", 2: "i16"}.get(work.size(p["sret"]), "i32")
        out.update(calls=work.calls, params=[work.kind(p) for p in work.signature["params"]
                                             if not (p["sret"] and work.in_register(p["sret"]))],
                   returns=returns)
    except lower.Refused as why:
        out["why"] = str(why)
    record.write_text(json.dumps(out), encoding="utf-8")
    if not ("why" in out and asked):  # a refusal that asked where its data is, is tried again next time
        wasm_build._stamp(record, wasm_build._digest(*made_from, json.dumps(out["names"], sort_keys=True)))
    return out


def _has_bits(members: list | None) -> bool:
    return members is None or any(m["bits"] or _has_bits(m["members"]) for m in members)


def _patch(header: Path) -> None:
    """Point wasm2c's loads and stores at the machine's bus (runtime.c)."""
    text = header.read_text(encoding="utf-8")
    load = re.compile(r"wasm_rt_memcpy\(&result, MEM_ADDR_MEMOP\(mem, addr, sizeof\(t1\)\),\s*\\\n\s*sizeof\(t1\)\);")
    store = re.compile(r"wasm_rt_memcpy\(MEM_ADDR_MEMOP\(mem, addr, sizeof\(t1\)\), &wrapped,\s*\\\n\s*sizeof\(t1\)\);")
    text, loads = load.subn("gba_load(&result, (u32)addr, sizeof(t1), _Generic((t1)0, f64: 1, default: 0));", text)
    text, stores = store.subn("gba_store((u32)addr, &wrapped, sizeof(t1), _Generic((t1)0, f64: 1, default: 0));", text)
    if loads != 1 or stores != 1:
        raise BuildError("wasm2c's loads and stores changed: the matched build can't place the game's memory.")
    text = text.replace("#define DEFINE_LOAD(", "void gba_load(void *, u32, unsigned, int);\nvoid gba_store(u32, const void *, unsigned, int);\n"
                        "#define DEFINE_LOAD(", 1)
    header.write_text(text, encoding="utf-8")


def build(functions: list[dict], address, thumb, image: bytes, out: Path, library: Path, *, log=print,
          stop=lambda: False, step=lambda phase, done=None, total=None: None, universal: bool = False, translated: Path | None = None,
          every: list[dict] = ()) -> dict:
    """Build every function of `functions` (compile_function) into `library`: {"built": [names], "why": {name: reason},
    "results": {name: record}}."""
    out = Path(out)
    objects = out / "o"
    objects.mkdir(parents=True, exist_ok=True)
    for tool in TOOLS:
        toolchains.ensure(tool, log=log)
    zig, wabt = toolchains.binary("zig"), toolchains.path("wabt")
    cache = Path(os.environ.get("DECOMPNET_ZIG_CACHE") or out / "zig-cache")
    env = {**os.environ, "ZIG_GLOBAL_CACHE_DIR": str(cache), "ZIG_LOCAL_CACHE_DIR": str(cache)}
    exe = ".exe" if os.name == "nt" else ""
    tools = {"zig": zig, "agbcc": toolchains.path("agbcc"),
             "cpp": toolchains.path("arm-gnu") / "bin" / f"arm-none-eabi-cpp{exe}",
             "key": wasm_build._digest(*(toolchains.fingerprint(toolchains.get(t)) for t in TOOLS), (HERE / "lower.py").read_bytes(), json.dumps(OBJECT_FLAGS),
                            (HERE / "source.py").read_bytes(), Path(__file__).read_bytes(),
                            (HERE / "abi.py").read_bytes(), (HERE / "placed.py").read_bytes(),
                            Path(lower.beir.__file__).read_bytes())}
    rom, results = Rom(image), {}
    step(STEPS[0], 0, len(functions))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(JOBS, os.cpu_count() or 1)) as pool:
        work = {pool.submit(compile_function, fn, objects, tools, address, thumb, rom, env): fn for fn in functions}
        try:
            for n, future in enumerate(concurrent.futures.as_completed(work), 1):
                if stop():
                    raise BuildError("Stopped.")
                results[work[future]["name"]] = future.result()
                step(STEPS[0], n, len(functions))
        except BaseException:
            for future in work:
                future.cancel()
            raise
    why = {name: r["why"] for name, r in results.items() if "why" in r}
    why.update(short_calls(functions, results))
    why.update({name: FALLS_OFF for name, r in results.items() if r.get("falls_off") and name not in why})
    built = sorted((f for f in functions if f["name"] not in why), key=lambda f: f["vram"])
    if not built:
        raise BuildError("None of the matched functions can run from C yet, so there is nothing to play this way."
                         + "".join(f" {n}: {w}." for n, w in list(why.items())[:3]))
    log(f"{len(built):,} matched functions compiled, {len(why):,} left to the ROM's own code")

    host = [*wasm_build.host_compiler(zig), *wasm_build.host_arch_flags(universal)]
    wanted = [objects / f"{f.get('id') or format(f['vram'], '08x')}.o" for f in built]
    table = "".join(_table_row(f) for f in built)
    others = "".join(_rest_row(f) for f in sorted(every, key=lambda f: (f["vram"], f["name"])))
    # the ROM's translation (rom_code.py), where there is one: its bytes, so a new Recompile rebuilds the library
    rom_units = rom_code.units(translated) if translated else []
    if translated and not rom_units:
        raise BuildError("The ROM's translation isn't there: Recompile the game again, then build.")
    key = wasm_build._digest(table, others, *(p.read_bytes() for p in wanted), (HERE / "runtime.c").read_bytes(), tools["key"], *host,
                             *(p.read_bytes() for p in rom_units), (HERE / "rom_code.py").read_bytes())
    if not wasm_build._fresh(library, key):
        generated = out / "c"
        shutil.rmtree(generated, ignore_errors=True)
        generated.mkdir()
        step(STEPS[1])
        module, listed = out / "game.wasm", out / "objects.txt"
        listed.write_text("\n".join([*(f'"{p.as_posix()}"' for p in wanted),  # (quoted: a folder may have spaces)
                                     *(f"--export=gba_entry_{_entry(f)}" for f in built)]),
                          encoding="utf-8")
        done = _run([zig, "wasm-ld", *LINK_FLAGS, f"@{listed}", "-o", module], out, env, stop=stop)
        if done.returncode:
            raise BuildError("The matched functions don't link: " + done.stderr.strip()[-600:])
        step(STEPS[2])
        parts = max(1, min(32, len(built) // 60))
        done = _run([wabt / "bin" / f"wasm2c{exe}", module, "-n", "game", *(["--num-outputs", parts] if parts > 1 else []),
                     "-o", generated / "game.c"], out)
        if done.returncode:
            raise BuildError("wasm2c failed: " + done.stderr.strip()[-600:])
        _patch(generated / "game-impl.h" if parts > 1 else generated / "game.c")
        (generated / "functions.inc").write_text(table, encoding="utf-8")
        (generated / "rest.inc").write_text(others, encoding="utf-8")
        shutil.copyfile(HERE / "runtime.c", generated / "runtime.c")
        units = sorted(generated.glob("*.c"))
        rom_flags, defined = [], []
        if rom_units:
            # (a jump to a function that is counted goes back to the machine too)
            keys = {f["vram"] | bool(f["thumb"]) for f in [*built, *every]}
            try:
                for unit in rom_units:
                    text = rom_code.patch(unit.read_text(encoding="utf-8"), keys)
                    (generated / f"rom-{unit.name}").write_text(text, encoding="utf-8")
                    units.append(generated / f"rom-{unit.name}")
                defined = [f"-DDECOMP_ROM_BLOCKS={rom_code.count(text)}"]
            except ValueError as error:
                raise BuildError(f"The ROM's translation can't go under your C: {error}.") from None
            # -O1: a game is megabytes of translated C, and more buys little
            rom_flags = ["-Drcg_blocks=rom_blocks", "-Drcg_block_count=rom_block_count", "-O1"]
        step(STEPS[3], 0, len(units))

        def compile_unit(unit: Path):
            return unit, _run([*host, "-O2", "-fPIC", "-std=gnu11", "-w", "-DWASM_RT_MEMCHECK_BOUNDS_CHECK=1", "-DWASM_RT_USE_MMAP=0",
                               "-DWASM_RT_NONCONFORMING_UNCHECKED_STACK_EXHAUSTION=1",
                               *(rom_flags if unit.name.startswith("rom-") else defined if unit.name == "runtime.c" else []),
                               "-I", generated, "-I", wabt / "include", "-c", unit, "-o", unit.with_suffix(".o")], out, env, 3600, stop)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(JOBS, os.cpu_count() or 1)) as pool:
            for n, (unit, done) in enumerate(pool.map(compile_unit, units), 1):
                if stop():
                    raise BuildError("Stopped.")
                if done.returncode:
                    raise BuildError(f"The library didn't compile ({unit.name}): " + _first_error(done.stderr))
                step(STEPS[3], n, len(units))
        pending = library.with_name("pending-" + library.name)
        # (or the library records the folder it was built in, the user's home among it, and an export would carry that)
        name = [f"-Wl,-install_name,@rpath/{library.name}"] if sys.platform == "darwin" else []
        done = _run([*host, "-shared", *name, *(u.with_suffix(".o") for u in units), "-o", pending], out, env, stop=stop)
        if done.returncode:
            raise BuildError("The library didn't link: " + done.stderr.strip()[-600:])
        pending.replace(library)
        wasm_build._stamp(library, key)
    return {"built": [f["name"] for f in built], "why": why, "results": results}


# how wide each kind of value is; None: not a plain value
_WIDTH = {"i1": 1, "i8": 1, "i16": 2, "i32": 4, "ptr": 4, "float": 4, "i64": 8, "double": 8}


def _disagreements(caller: str, call: dict, callee: dict) -> list[dict]:
    """How one call disagrees with the function its C defines, as port/wasm/calls.py names the kinds."""
    base = {"caller": caller, "callee": call["callee"]}
    declared, passed = callee["params"], call["passed"]
    out, takes = [], call["result"] != "void"
    variadic = "..." in declared
    if takes and callee["returns"] == "void":
        out.append({**base, "kind": "void-result"})
    elif takes and _WIDTH.get(call["result"]) != _WIDTH.get(callee["returns"]):
        out.append({**base, "kind": "result-type", "passed": call["result"], "declared": callee["returns"]})
    if variadic != call["variadic"]:
        out.append({**base, "kind": "variadic-declared-fixed" if variadic else "fixed-declared-variadic"})
    if variadic:
        return out
    if len(passed) != len(declared):
        out.append({**base, "kind": "missing-arguments" if len(passed) < len(declared) else "extra-arguments",
                    "passed": len(passed), "declared": len(declared)})
    for n, (mine, theirs) in enumerate(zip(passed, declared), 1):
        if mine.startswith("struct ") and theirs.startswith("struct "):
            if mine != theirs:
                out.append({**base, "kind": "by-value-size", "argument": n, "passed": int(mine[7:]), "declared": int(theirs[7:])})
        elif _WIDTH.get(mine, mine) != _WIDTH.get(theirs, theirs):
            out.append({**base, "kind": "argument-type", "argument": n, "passed": mine, "declared": theirs})
    return out


def short_calls(functions: list[dict], results: dict) -> dict[str, str]:
    """{caller: why} for the functions that pass a callee fewer arguments than it takes: the others are whatever the
    registers hold on the console, which the C doesn't say, so these run as the ROM's own code."""
    return {name: f"it calls {r['callee']} with fewer arguments than it takes, which only its instructions say"
            for name, records in disagreements(functions, results).items() for r in records if r["kind"] == "missing-arguments"}


def disagreements(functions: list[dict], results: dict) -> dict[str, list[dict]]:
    """{caller: [records]} for calls.json: every call from C to a function in C whose two sides disagree."""
    shared = {f["vram"] for f in functions if f.get("copy")}  # which of several overlays a call meets isn't told
    at = {f["vram"]: results[f["name"]] for f in functions
          if "params" in results.get(f["name"], {}) and f["vram"] not in shared}
    out = {}
    for f in functions:
        records = [r for call in results.get(f["name"], {}).get("calls", ()) if call["address"] in at
                   for r in _disagreements(f["name"], call, at[call["address"]])]
        if records:
            out[f["name"]] = records
    return out
