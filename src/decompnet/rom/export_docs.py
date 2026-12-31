"""What an exported project tells the next person or agent: its AGENTS.md, the compiler guides and tips that matched
it, where the close attempts are, a notice of what belongs to whom, and decomp.yaml for community tools.

A three-line AGENTS.md was all an export said about how to carry on, while the community projects imported in
December 2026 ship their compiler, their tricks, their near-misses and their versions' hashes."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml

# The first line of a generated document: a repository keeps its own AGENTS.md and NOTICE.md (KEPT_DOCS), but one
# that still starts with this is ours and follows the next export.
MARK = "<!-- Written by decompdecomp: delete this line to keep your own edits. -->"
_OLD_AGENTS = "# Working on this decompilation\n\n- Goal: C that the original compiler"

NOTES_PER_FUNCTION = 2
NOTE_LENGTH = 600
TIPS = 40


def generated(path: Path) -> bool:
    """Whether a document is one an export wrote, and nobody has claimed."""
    try:
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeError):
        return False
    return text.startswith(MARK) or (path.name == "AGENTS.md" and text.startswith(_OLD_AGENTS))


def _comment(text: str) -> str:
    return " ".join(str(text).split()).replace("*/", "* /").replace("/*", "/ *")


def write_near_misses(net, proj, out: Path, functions, rows, headers, units, cfg, compiler_for) -> int:
    """`nonmatching/<segment>/<function>.c`: the closest C for each function still in assembly, under
    `#ifdef NON_MATCHING`. build.py never compiles them."""
    from .. import toolchains
    from .export import exported_source

    store = net.project_store(proj["id"])
    count = 0
    for f in functions:
        row = rows.get((f["vram"], f["rom"]))
        if f["kind"] == "c" or row is None or row["status"] != "open":
            continue
        source, score = row["best_source"], row["best_score"]
        if not source or score is None:
            continue
        notes = [n["text"] for n in store.all(
            "SELECT text FROM notes WHERE function_id=? ORDER BY created_at DESC,id DESC LIMIT ?",
            row["id"], NOTES_PER_FUNCTION)]
        unit = net._effective_unit(row, units)
        include = f"common_{unit}.h" if unit else "common.h"
        compiler = compiler_for(cfg, row["vram"], row)
        try:
            prelude = toolchains.source_prelude(toolchains.get(compiler["toolchain"]), source + "\n" + headers[unit], row["target"])
        except toolchains.ToolchainError:
            prelude = ""
        head = [f"/* {f['name']} (0x{f['vram']:08X}): does NOT match yet. Score {score}; 0 matches, lower is closer.",
                *(f" * Note: {_comment(n)[:NOTE_LENGTH]}" for n in notes), " */"]
        path = out / "nonmatching" / f["seg"] / f"{f['name']}.{'cpp' if '::' in source else 'c'}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(head) + "\n#ifdef NON_MATCHING\n"
                        + exported_source(prelude, include, source).rstrip("\n") + "\n#endif\n", encoding="utf-8")
        count += 1
    return count


def guide_topics(console, build: dict) -> list[str]:
    """The guides that apply to this export: the console's, and each compiler's."""
    used = [build["compiler"].get("toolchain")]
    used += [r.get("toolchain") for r in build.get("compiler_ranges") or ()]
    used += [p.get("toolchain") for p in (build.get("function_compilers") or {}).values()]
    topics = [*console.guides, console.id]
    for tid in filter(None, used):
        if tid.startswith("ido"):
            topics += ["ido", "ido-stages"]
        elif tid.startswith("sn"):
            topics += ["sn64", "sn64-matching"] if console.id == "n64" else []
        elif "kmc" in tid:
            topics.append("gcc-kmc")
        elif tid.startswith("mwcc"):
            topics.append("mwcc")
        elif tid.startswith("agbcc"):
            topics.append("agbcc")
        elif tid.startswith("gcc") and console.id == "n64":
            topics.append("gcc-variants")
    return list(dict.fromkeys(topics))


def _matching(console, build: dict, tips: list[str]) -> str:
    from ..app.tools import guide_text

    parts = [f"{MARK}\n# Matching notes for this game\n\nThe guides decompdecomp's agents read for its console and "
             "compilers. Names such as `try_compiler` or `search_flags` are decompdecomp's own tools; the facts about "
             "the compilers hold with any tool."]
    if tips:
        parts.append("## What worked on this game\n\n" + "\n".join(f"- {t}" for t in tips))
    for topic in guide_topics(console, build):
        text = guide_text(topic, console.id)
        if not text.startswith("Guides (call guide"):  # (a console without a guide of that name)
            parts.append(text.strip())
    return "\n\n".join(parts) + "\n"


def _tips(net, proj) -> list[str]:
    try:
        rows = net.project_store(proj["id"]).all(
            "SELECT text FROM knowledge WHERE project_id=? AND status='accepted' ORDER BY id DESC LIMIT ?",
            proj["id"], TIPS)
    except sqlite3.OperationalError:  # a project nobody has shared a finding in
        return []
    return [" ".join(r["text"].split()) for r in rows]


def _compiler_lines(build: dict) -> str:
    default = build["compiler"]
    flags = default.get("flags")
    flags = " ".join(flags) if isinstance(flags, list) else flags
    lines = [f"- Default: `{default.get('toolchain')}`" + (f" with `{flags}`" if flags else " with its default flags")]
    for r in build.get("compiler_ranges") or ():
        span = " to ".join(f"0x{r[k]:08X}" for k in ("start", "end") if isinstance(r.get(k), int))
        lines.append(f"- {span or 'A range'}: `{r.get('toolchain')}`")
    if own := len(build.get("function_compilers") or {}):
        lines.append(f"- {own} function(s) have a compiler profile of their own (`function_compilers` in `build.json`).")
    return "\n".join(lines)


def _agents(title: str, console_name: str, build: dict, near: int) -> str:
    closest = (f"   - {near} open function(s) have a close attempt in `nonmatching/` (`progress/best/` in a published "
               "repository). Start from it: it is usually most of the way there.\n") if near else ""
    return f"""{MARK}
# Working on this decompilation of {title} ({console_name})

The goal is C that the original compiler turns into exactly the original bytes. `python3 build.py` must end with
"identical". A near-miss is not a match.

## Compilers

{_compiler_lines(build)}

Read `MATCHING.md` before writing any C: it says how these compilers behave.

## One function at a time

1. Pick a function in `asm/nonmatchings/`. Small ones near functions already in C teach the types soonest.
{closest}2. Write it as `src/<segment>/<name>.c`: one function, `#include "common.h"` first.
3. Add `{{"kind": "c", "src": ..., "obj": ...}}` to `objects` in `build.json` and point the function's line in
   `game.ld` at the new object (copy an existing entry).
4. Run `python3 build.py`. To compare instructions, run `python3 build.py targets` and open the folder in
   [objdiff](https://github.com/encounter/objdiff). `python3 build.py status` counts the functions in C.

## Rules

- Never edit `baserom*`, `asm/` or the addresses in `game.ld` to force a match.
- Fix types, prototypes and structs in `include/common.h` first; many register differences come from a wrong one.
- Prefer plain C. Where a line is there only to steer the compiler, mark it `/* FAKE: why */` so it can be revisited.
- Never commit the game, its assembly or its assets.
"""


def _notice(title: str, build: dict) -> str:
    tools = "\n".join(f"- {t['name']}" for t in build.get("tools", {}).values())
    return f"""{MARK}
# Notices

{title}'s code, data and trademarks belong to their rights holders. This tree grants no rights to them, and holds
no copy of the game once its ignored files are left out.

`build.py` and `export_entry.py` are part of [decompdecomp](https://github.com/RetroReversing/decompdecomp) (AGPL-3.0).
`build.py` downloads these tools, each under its own licence, and asks before fetching proprietary ones:

{tools or '- none'}

Names of functions and data are a decompiler's choice unless their source says otherwise.
"""


def _decomp_yaml(title: str, platform: str, build: dict) -> str:
    cartridge = build.get("cartridge")
    paths = {"target": cartridge["image"] if cartridge else build["image"], "build_dir": "build",
             "asm": "asm", "nonmatchings": "asm/nonmatchings"}
    if not cartridge:  # a compressed cartridge's build links its expanded image, which is not the target
        paths["compiled_target"] = build["output"]
    version = {"name": "original", "fullname": title, "sha1": (cartridge or build)["sha1"], "paths": paths}
    return yaml.safe_dump({"name": title, "platform": platform, "versions": [version]}, sort_keys=False,
                          allow_unicode=True)


def write(net, proj, out: Path, console, build: dict, near: int) -> None:
    """Every document but the README (export.py writes that)."""
    title = proj["name"]
    (out / "AGENTS.md").write_text(_agents(title, console.name, build, near), encoding="utf-8")
    (out / "MATCHING.md").write_text(_matching(console, build, _tips(net, proj)), encoding="utf-8")
    (out / "NOTICE.md").write_text(_notice(title, build), encoding="utf-8")
    (out / "decomp.yaml").write_text(_decomp_yaml(title, console.id, build), encoding="utf-8")
