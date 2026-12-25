"""What a mod made in the Modding tab needs to build for N64Recomp's own mod loader (docs/MODDING.md; the connector's
`Console.recomp_mods`).

The mod's folder is already in the layout of N64Recomp's mod template (`mod.toml`, `src/`, `include/`), and its C
uses that template's `modding.h`. What only the game's project knows is where the game's functions and data are:
RecompModTool resolves a mod's `RECOMP_PATCH` and `RECOMP_HOOK` targets, and the game functions and variables its C
names, against reference symbol files. They are written here from the project's own split, in the format N64Recomp
reads and dumps (`recomp.symbols`): names, addresses and sizes, never the game's code or data.

Building the `.nrm` itself (a MIPS clang, ld.lld and RecompModTool, with the template's Makefile and linker script)
is the user's step for now: none of those is pinned in toolchains.toml (ROADMAP.md, "Build a recompiler mod in the
app").
"""

from __future__ import annotations

import re

from . import recomp

NAME = "N64Recomp"
FOLDER = "syms"
README = """\
# {name}

{summary}

This is the source of a mod in N64Recomp's mod format, made in decompdecomp's Modding tab.

## Build it for a recompiled port ({recompiler})

1. Get N64Recomp's mod template (it has the Makefile, the linker script `mod.ld` and `include/modding.h`), with the
   tools it asks for: clang and ld.lld with MIPS support, and N64Recomp's `RecompModTool`.
2. Copy this folder's `mod.toml`, `src/`, `include/` and `{folder}/` over the template's.
3. Run `make`, then `RecompModTool mod.toml build`: the result is `build/{id}.nrm`, which a recompiled port of the
   game loads from its mods folder.

`{folder}/` holds the game's reference symbols ({functions:,} functions, {data:,} data symbols): the names and
addresses this mod's `RECOMP_PATCH` and `RECOMP_HOOK` targets, and the game functions and variables its C uses, are
resolved against. They come from the decompdecomp project the mod was made in. A port built from another split of the
game needs its own (N64Recomp's `--dump-context` writes them).

## Build it into a decomp

The same source compiles into the game's own C, with no recompiler: open the game's project in decompdecomp, choose
Modding, Import this zip, and Play with mods (or export the modded source). See decompdecomp's docs/MODDING.md.

No game code or data is in this folder: the mod's C names the game's functions, and that is all.
"""


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower() or "game"


def data_symbols(segments: list[dict], data: list[dict]) -> str:
    """N64Recomp's data reference symbols: each section's variables by address."""
    out = []
    for s in segments:
        size = s["rom_end"] - s["rom_start"]
        inside = sorted((d for d in data if s["vram"] <= d["vram"] < s["vram"] + size), key=lambda d: d["vram"])
        if not inside:
            continue
        out.append(f"[[section]]\nname = {recomp._toml_name(s['name'])}\nrom = 0x{s['rom_start']:X}\n"
                   f"vram = 0x{s['vram']:X}\nsize = 0x{size:X}\n\nsymbols = [\n"
                   + "".join(f"    {{ name = {recomp._toml_name(d['name'])}, vram = 0x{d['vram']:X} }},\n" for d in inside)
                   + "]\n")
    return "\n".join(out)


def files(manifest, segments: list[dict], functions: list[dict], data: list[dict]) -> tuple[object, dict[str, str]]:
    """The manifest as the export carries it (naming the symbol files) and the files added to the mod's zip, {path:
    text}. `functions`: [{"name", "vram", "rom", "size"}] of the project's split; `data`: [{"name", "vram"}]."""
    from dataclasses import replace

    game = _slug(manifest.game_id or "game")
    listed = [f for f in functions if recomp.is_c_name(f["name"])]
    named = [d for d in data if recomp.is_c_name(d["name"])]
    function_file, data_file = f"{FOLDER}/{game}.syms.toml", f"{FOLDER}/{game}.datasyms.toml"
    data_text = data_symbols(segments, named)
    out = {function_file: recomp.symbols(segments, listed)}
    if data_text:
        out[data_file] = data_text
    manifest = replace(manifest, func_reference_syms_file=function_file,
                       data_reference_syms_files=[data_file] if data_text else [])
    out["README.md"] = README.format(
        name=manifest.display_name or manifest.id, summary=manifest.short_description or manifest.description or "",
        recompiler=NAME, folder=FOLDER, id=manifest.id, functions=len(listed), data=len(named))
    return manifest, out
