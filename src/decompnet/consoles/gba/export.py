"""Export a Game Boy Advance project as a rebuildable source tree: the base for ports and mods.

Like export.py for MIPS games: luvdis's assembly (with the project's names) for everything not decompiled yet, the
matched functions as C built with agbcc, and a linker script that puts every piece at its address in the ROM. The
build links it with the Arm GNU toolchain and checks the result against your copy, byte for byte. The assembly is
made from the game, so it stays out of git: build.py regenerates it from your copy with luvdis.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from ...app.source_folders import folder_of
from ...arch import arm
from ...readme_links import DECOMPDECOMP, START_YOUR_OWN
from ...rom import export_workers
from ...rom.export import exported_source
from ...rom.export_process import progress_step
from ...rom.export_process import verify as verify_build
from ...rom.symbols import AUTO_NAME
from . import observed, pointers
from .split import BASE

SEGMENT = "game"  # the one segment a cartridge's code is listed under: repository sync and ByteMatch name a function `seg/name`


def sync_fields(functions: list[dict]) -> bool:
    """Give each function the fields the repository sync and the ByteMatch report read (`seg`, `vram`, `rom`) beside
    the ones this build uses (`addr`, `thumb`, `size`, `c`). Whether any function changed."""
    changed = False
    for fn in functions:
        wanted = {"seg": fn.get("seg", SEGMENT), "vram": fn["addr"], "rom": fn["addr"] - BASE}
        if any(fn.get(key) != value for key, value in wanted.items()):
            fn.update(wanted)
            changed = True
    return changed


def objdiff_json(functions: list[dict]) -> str:
    """objdiff's units, one per function: its original assembly (`build.py targets` makes the object) against the C
    object the build makes for it, once it has C. Exact C with inline assembly has a category, so a report tells it
    apart from plain C."""
    units = []
    for fn in functions:
        unit = {"name": f"{fn['seg']}/{fn['name']}", "target_path": f"build/asm/fn/{fn['name']}.o",
                "metadata": {"complete": bool(fn.get("c")), "source_path": fn.get("c")}}
        if fn.get("c") and fn.get("inline_asm"):
            unit["metadata"]["progress_categories"] = ["inline_asm"]
        if fn.get("c"):
            unit["base_path"] = "build/" + Path(fn["c"]).with_suffix(".o").as_posix()
        units.append(unit)
    config = {"build_base": False, "build_target": False, "units": units}
    if any("progress_categories" in unit["metadata"] for unit in units):
        config["progress_categories"] = [{"id": "inline_asm", "name": "Inline assembly"}]
    return json.dumps(config, indent=2)


def migrate_export(stage: Path, manifest: dict) -> set[str]:
    """Bring an export made before ByteMatch support up to date in `stage`: the fields the sync reads in build.json and
    objdiff.json. The names of the files written."""
    written = set()
    if sync_fields(manifest["functions"]):
        (stage / "build.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        written.add("build.json")
    units = objdiff_json(manifest["functions"])
    if not (stage / "objdiff.json").is_file() or (stage / "objdiff.json").read_text(encoding="utf-8") != units:
        (stage / "objdiff.json").write_text(units, encoding="utf-8")
        written.add("objdiff.json")
    return written


def export_gba(net, slug: str, out: Path, log=print) -> dict:
    progress_step(log, 1, "Preparing export inputs")
    proj = net._project(slug)
    cfg = net.cfg(proj)
    work = Path(proj["root"])
    image = (work / cfg["rom"]["file"]).read_bytes()
    if out.exists():
        for child in out.iterdir():
            if child.name != ".git":
                shutil.rmtree(child) if child.is_dir() else child.unlink()
    out.mkdir(parents=True, exist_ok=True)

    rows = net.project_store(proj['id']).all("SELECT * FROM functions WHERE project_id=? ORDER BY vram", proj["id"])
    syms = net.symbols(proj["id"])
    units = net._unit_contexts(proj["id"])
    # an imported decomp's sources each keep their own header, which the check below compiles them against
    headers = {unit: context["header"] if context else "" for unit, context in net._contexts(proj["id"], {*units, ""}).items()}
    (out / "include").mkdir(exist_ok=True)
    (out / "include" / "common.h").write_text(headers[""], encoding="utf-8")

    log("checking the matched functions and writing them as C")
    functions, fallback, includes = [], [], {}
    def has_match(row):
        return row["status"] == "matched" and bool(row["matched_source"])

    def check_match(row):
        thumb = "arm_func_start" not in (row["asm"] or "")
        header = headers[net._effective_unit(row, units)]
        return _check_c(net, proj, row, thumb, header)

    check = getattr(log, 'check_cancel', lambda: None)
    with export_workers.ordered(check_match, filter(has_match, rows), check) as results:
        for index, row in enumerate(rows):
            check()
            progress_step(log, 2, 'Checking exported functions', done=index, total=len(rows), function=row['name'])
            thumb = "arm_func_start" not in (row["asm"] or "")
            f = {"name": row["name"], "addr": row["vram"], "size": len(row["target"]), "thumb": thumb}
            sync_fields([f])
            functions.append(f)
            if not has_match(row):
                continue
            if why := next(results):
                fallback.append((row["name"], why))
                continue
            # the folder a person or an agent filed it in (app/source_folders.py), else src/ itself
            src = out / "src" / folder_of(row) / f"{row['name']}.c"
            src.parent.mkdir(parents=True, exist_ok=True)
            unit = net._effective_unit(row, units)
            include = f"common_{unit}.h" if unit else "common.h"
            if unit:
                (out / "include" / include).write_text(headers[unit], encoding="utf-8")
            includes[row["name"]] = include
            src.write_text(exported_source("", include, row["matched_source"]), encoding="utf-8")
            f["c"] = src.relative_to(out).as_posix()
            if (row["inline_asm"] or 0) > 0:
                f["inline_asm"] = True  # exact, but not matched in C (asm_type.py)

    progress_step(log, 3, 'Writing data and layout')
    names = {f["name"] for f in functions}
    symbols = {s.name: s.address for s in syms.by_name.values() if s.name not in names and not AUTO_NAME.match(s.name)}
    log("finding which words of the game are addresses, so they can be written as names")
    proof = pointers.analyze(image, [(f["addr"], f["size"], f["thumb"]) for f in functions], check,
                             named=symbols.values())
    cancel = getattr(log, "cancel_event", None)
    watched, copies = observed.words(work, work / cfg["rom"]["file"], image,
                                     stop=cancel.is_set if cancel else lambda: False, log=log)
    watched -= proof.words
    if watched:
        log(f"{len(watched)} more words the running game used as addresses")
    proof.words |= watched
    beside = pointers.kin(image, [(f["addr"], f["size"], f["thumb"]) for f in functions], proof.words)
    proof.words |= beside
    proof.loaded -= watched | beside
    # code the game copies out of the ROM in one go stays together: padding inside it would change what arrives
    code_end = max((f["addr"] + f["size"] for f in functions), default=BASE)
    copied = [(source, source + size - 1) for source, size in copies if source < code_end]
    by_name = {f["name"]: f for f in functions}
    for row in rows:
        f = by_name[row["name"]]
        if not f.get("c"):
            continue
        check()
        named = _with_names(net, proj, row, f, image, proof.words, functions, headers[net._effective_unit(row, units)])
        if named is not None:
            text, f["named"] = named  # (what app/build_copies.py needs to read the project's own C back)
            (out / f["c"]).write_text(exported_source("", includes[row["name"]], text), encoding="utf-8")

    # luvdis writes the project's names: every function by name, ARM or Thumb
    (out / "functions.cfg").write_text("# [arm_func|thumb_func] <address> <name>: read by luvdis in build.py\n" + "".join(
        f"{'thumb_func' if f['thumb'] else 'arm_func'} 0x{f['addr']:X} {f['name']}\n" for f in functions), encoding="utf-8")
    build = {
        "title": proj["name"], "platform": "gba", "image": "baserom.gba", "output": "build/game.gba",
        "sha1": hashlib.sha1(image).hexdigest(), "base": BASE, "compiler": cfg["compiler"],
        "compiler_ranges": cfg.get("compiler_ranges") or [], "function_compilers": cfg.get("function_compilers") or {},
        "functions": functions, "symbols": dict(sorted(symbols.items(), key=lambda kv: kv[1])),
        # words proven to be addresses (written as names), where no padding can go, and what stayed a number (pointers.py)
        "pointers": sorted(proof.words), "ends": sorted(proof.ends), "loaded": sorted(proof.loaded),
        "fixed_ram": sorted(proof.fixed_ram), "watched": sorted(watched), "copied": copied, "glued": proof.glued, "calls": sorted(proof.calls.items()),
    }
    (out / "build.json").write_text(json.dumps(build, indent=1), encoding="utf-8")
    (out / "objdiff.json").write_text(objdiff_json(functions), encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("export_build.py"), out / "build.py")
    shutil.copyfile(work / cfg["rom"]["file"], out / "baserom.gba")
    with_asm = sum(1 for f in functions if f.get("inline_asm"))
    matched = sum(1 for f in functions if f.get("c")) - with_asm
    _docs(out, proj["name"], matched, len(functions), fallback, with_asm)
    (out / ".gitignore").write_text("build/\nbaserom*\nasm/\n", encoding="utf-8")

    log("building the exported project to check it rebuilds the game byte for byte")
    proc = verify_build([sys.executable, "build.py"], out, log)
    identical = proc.returncode == 0 and "identical" in proc.stdout
    if not identical:
        log((proc.stdout + proc.stderr)[-3000:])
    return {"path": str(out), "identical": identical, "matched": matched, "inline_asm": with_asm, "functions": len(functions),
            "fallback": fallback, "log": (proc.stdout + proc.stderr)[-3000:]}


def _with_names(net, proj, row, f: dict, image: bytes, proven: set[int], functions: list[dict],
                header: str) -> tuple[str, dict] | None:
    """A matched function's C with the proven addresses it writes as numbers (`*(s32 *)0x083C0780`) written as names,
    so they move with what they point at, and the record that undoes it (app/build_copies.py `_unnamed`). Kept only if
    it still compiles to the game's bytes; None otherwise."""
    entries = {g["addr"] | (1 if g["thumb"] else 0): g["name"] for g in functions}
    values = {int.from_bytes(image[at - BASE:at - BASE + 4], "little")
              for at in proven if f["addr"] <= at < f["addr"] + f["size"]}
    names = {value: entries.get(value) or f"D_{value:08X}" for value in sorted(values) if value >= BASE}
    numbers = []

    def written(match):
        if (name := names.get(int(match[1], 16))) is None:
            return match[0]
        numbers.append([name, match[0]])
        return f"((u32){name})"

    source = re.sub(r"\b0x([0-9a-f]+)u?l?\b", written, row["matched_source"], flags=re.IGNORECASE)
    if not numbers:
        return None
    used = {name for name, _ in numbers}
    declared = "\n".join(f"extern void {name}(void);" if value in entries else f"extern u8 {name}[];"
                         for value, name in names.items() if name in used) + "\n\n"
    # (a header that already declares one of them refuses a second, different declaration: try without)
    for first in (declared, ""):
        if _check_c(net, proj, {**dict(row), "matched_source": first + source}, f["thumb"], header) is None:
            return first + source, {"declared": first, "numbers": numbers}
    return None


def _check_c(net, proj, row, thumb: bool, header: str) -> str | None:
    """Why a matched function can't be C in the tree (None: it can)."""
    if row["vram"] % 4:
        return "it starts halfway a word, where agbcc never puts a function"
    if re.search(r"\bstatic\b[^;{]*\b" + re.escape(row["name"]) + r"\s*\(", row["matched_source"] or ""):
        return "a static function: kept as assembly so its callers link to its Thumb symbol"
    compiled = net._compile(proj, header, row["matched_source"], row)
    if not compiled.ok:
        return "doesn't compile any more"
    if compiled.language == "c++":
        # build.py compiles src/<name>.c files as C, which agbcp refuses: one such function would stop the whole rebuild
        return "built as C++, which this tree doesn't compile yet"
    from io import BytesIO

    from elftools.elf.elffile import ELFFile

    symtab = ELFFile(BytesIO(compiled.obj)).get_section_by_name(".symtab")
    sym = next((s for s in symtab.iter_symbols() if s.name == row["name"]), None) if symtab else None
    if sym is not None and sym["st_info"]["bind"] == "STB_LOCAL":
        return "a static function: kept as assembly so its callers link to its Thumb symbol"
    linked = arm.link(compiled.obj, row["name"], arm.ArmTarget(row["name"], row["vram"], row["target"], thumb),
                      net.symbols(proj["id"]), net.reader(proj, row))
    if not linked.exact:
        return "no longer matches"
    own = {}
    for section, offsets in linked.placements.items():
        base = {addr - off for off, addr in offsets.items()}
        if len(base) != 1:
            return "its own data isn't laid out like the game's"
        own[section] = base.pop()
    if own:
        # The tree places a matched function's code at its address; its own literal pool/table would overlap the
        # assembly bytes the rest of the ROM keeps there. Keep such a function as assembly for now (B5).
        return "its own data (a literal pool or table) needs a section of its own"
    return None


def _docs(out: Path, title: str, matched: int, total: int, fallback, with_asm: int = 0) -> None:
    asm = f"{with_asm} more are C with a few instructions of inline assembly; " if with_asm else ""
    notes = "".join(f"\n- `{n}`: kept as assembly, {why}" for n, why in fallback)
    (out / "README.md").write_text(f"""# {title} (decompilation)

A matching decompilation of {title} for the Game Boy Advance, started with {DECOMPDECOMP}.
{matched} of {total} functions are C that agbcc (or old_agbcc and agbcc_arm, where the game used them) compiles to
exactly the original code; {asm}the rest is still assembly.
`build.py` rebuilds the ROM from this tree and checks it against your original, byte for byte.

{START_YOUR_OWN}

## Build

1. Put your own copy of the game here as `baserom.gba` (it is in `.gitignore`; never commit it).
2. `python build.py` (needs decompdecomp installed, for agbcc, luvdis and the Arm GNU toolchain).

The first build disassembles your copy with [luvdis](https://github.com/aarant/luvdis) into `asm/`, one file per
function, using the names in `functions.cfg`.

## Layout

| Path | What it is |
| :-- | :-- |
| `src/<folder>/<function>.c` | Decompiled functions, one per file, each matching the original. |
| `asm/` | Assembly of everything else, made from your copy by the first build. |
| `include/common.h` | Types, structs and prototypes worked out so far. |
| `include/common_<source>.h` | The header of one imported source file, for the functions that came with it. |
| `functions.cfg` | Every function's address and name (rename here, then delete `asm/` to regenerate). |
| `build.json`, `build.py` | What's where, and the build. `build/game.ld` puts every piece at its address. |
| `objdiff.json` | Per-function units for [objdiff](https://github.com/encounter/objdiff) and the ByteMatch report (`python build.py targets` makes their targets; build first, so it knows how the C writes each address). |

Keep going with any tool: write a function as `src/<name>.c`, run `python build.py check <name>`, then
`python build.py`. When it says *identical*, the ROM still matches. This is the base for ports and mods: once
everything is C, the game can be rebuilt, changed and moved to other platforms.

The game's code and data belong to their rights holder: keep this tree to yourself unless you have the right to
share it.{chr(10) + chr(10) + '## Notes' + notes if notes else ''}
""", encoding="utf-8")
    (out / "AGENTS.md").write_text("""# Working on this decompilation

- Goal: C that agbcc turns into exactly the original bytes. `python build.py` must end with "identical".
- Pick a function from `asm/`, write it as `src/<name>.c` (one function, `#include "common.h"` first), then
  `python build.py check <name>`: it compiles it, compares it with the original and records it in `build.json`.
- Shared types and prototypes go in `include/common.h`. Never edit `baserom.gba` or `asm/` to force a match.
""", encoding="utf-8")
