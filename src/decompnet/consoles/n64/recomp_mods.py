"""What a mod made in the Modding tab needs to build for N64Recomp's own mod loader (docs/MODDING.md; the connector's
`Console.recomp_mods`).

The mod's folder is already in the layout of N64Recomp's mod template (`mod.toml`, `src/`, `include/`), and its C
uses that template's `modding.h`. What only the game's project knows is where the game's functions and data are:
RecompModTool resolves a mod's `RECOMP_PATCH` and `RECOMP_HOOK` targets, and the game functions and variables its C
names, against reference symbol files. They are written here from the project's own split, in the format N64Recomp
reads and dumps (`recomp.symbols`): names, addresses and sizes, never the game's code or data.

`build` makes the `.nrm` a recompiled port loads, the way the template's Makefile does: each of the mod's C files
is compiled for MIPS by the pinned Zig's clang with the template's flags, linked by its ld.lld with the template's
linker script, and read by RecompModTool (pinned as `recompmodtool`, the same N64Recomp source as the recompiler)
against the reference symbols. `MODDING_H` and `LINKER_SCRIPT` are the template's own files (Zelda64Recomp's
MMRecompModTemplate, CC0), so a mod that builds here builds there.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import tempfile
import zipfile
from dataclasses import replace
from pathlib import Path

from ... import limits
from ...mods import options
from . import recomp

NAME = "N64Recomp"
FOLDER = "syms"
README = """\
# {name}

{summary}

This is the source of a mod in N64Recomp's mod format, made in decompdecomp's Modding tab.

## Build it for a recompiled port ({recompiler})

decompdecomp builds it itself: Modding, the mod's ⋮ menu, Build for {recompiler} (.nrm). By hand:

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


# The pinned tools a build needs (toolchains.toml), for the app to install and hand over: {id: its program}.
TOOLS = ("zig", "recompmodtool")
# N64Recomp's mod template's `include/modding.h` and `mod.ld`, as they are (CC0): the section names are what
# RecompModTool reads a mod's patches, hooks, imports, exports, events and callbacks from.
MODDING_H = r"""#ifndef __MODDING_H__
#define __MODDING_H__

// Do not edit these defines. They use special section names that the recomp mod tool recognizes for specific modding functionality.

#ifdef __cplusplus
#   define EXTERNC extern "C"
#else
#   define EXTERNC
#endif

// The RECOMP_IMPORT has the following attributes:
//   noinline: Prevent import function definitions from being inlined, allowing the mod tool to find relocs. 
//   weak: Allow import definitions to be in headers without triggering multiple definition errors.
#define RECOMP_IMPORT(mod, func) \
    _Pragma("GCC diagnostic push") \
    _Pragma("GCC diagnostic ignored \"-Wunused-parameter\"") \
    _Pragma("GCC diagnostic ignored \"-Wreturn-type\"") \
    EXTERNC __attribute__((noinline, weak, used, section(".recomp_import." mod))) func {} \
    _Pragma("GCC diagnostic pop")

#define RECOMP_EXPORT EXTERNC __attribute__((retain, section(".recomp_export")))

#define RECOMP_PATCH EXTERNC __attribute__((retain, section(".recomp_patch")))

#define RECOMP_FORCE_PATCH EXTERNC __attribute__((retain, section(".recomp_force_patch")))

#define RECOMP_DECLARE_EVENT(func) \
    _Pragma("GCC diagnostic push") \
    _Pragma("GCC diagnostic ignored \"-Wunused-parameter\"") \
    EXTERNC __attribute__((retain, noinline, weak, used, section(".recomp_event"))) void func {} \
    _Pragma("GCC diagnostic pop")

#define RECOMP_CALLBACK(mod, event) __attribute__((retain, section(".recomp_callback." mod ":" #event)))

#define RECOMP_HOOK(func) __attribute__((retain, section(".recomp_hook." func)))

#define RECOMP_HOOK_RETURN(func) __attribute__((retain, section(".recomp_hook_return." func)))

#endif
"""
LINKER_SCRIPT = """RAMBASE    = 0x81000000;

MEMORY {
    extram(ARWX) : ORIGIN = RAMBASE, LENGTH = 64M
}

SECTIONS {
    /* All of the sections needed will get passed through to output sections automatically. */
    /* Therefore, all that's needed in the sections command is the discards. */

    /DISCARD/ : { *(.got) *(.MIPS.abiflags) *(.reginfo) *(.pdr) *(.comment) }
}
"""
# The template's Makefile's flags. Its `-nostdinc` stays, with the compiler's own freestanding headers (stdint.h,
# stddef.h, stdarg.h) after everything else: the template gets those from the decomp it is set up for.
CFLAGS = ("-target", "mips", "-mips2", "-mabi=32", "-O2", "-G0", "-mno-abicalls", "-mno-odd-spreg",
          "-mno-check-zero-division", "-fomit-frame-pointer", "-ffast-math", "-fno-unsafe-math-optimizations",
          "-fno-builtin-memset", "-Wall", "-Wextra", "-Wno-incompatible-library-redeclaration", "-Wno-unused-parameter",
          "-Wno-unknown-pragmas", "-Wno-unused-variable", "-Wno-missing-braces", "-Wno-unsupported-floating-point-opt",
          "-Werror=section", "-D_LANGUAGE_C", "-DMIPS", "-nostdinc", "-ffunction-sections")
LDFLAGS = ("-nostdlib", "-T", "mod.ld", "-Map", "build/mod.map", "--unresolved-symbols=ignore-all", "--emit-relocs",
           "-e", "0", "--no-nmagic", "-gc-sections")
GAME_HEADER = "common.h"
PACKED = ("mod_syms.bin", "mod_binary.bin", "mod.json")  # what RecompModTool writes, and a .nrm is a zip of
_INCLUDES_GAME = re.compile(r'^[ \t]*#[ \t]*include[ \t]+"common(_\w+)?\.h"', re.M)
_NAME = re.compile(r"[A-Za-z0-9_.-]+")


def _run(argv: list, cwd: Path, env: dict, what: str) -> str:
    """One tool of the build, capped and timed; its output, or a RecompError that says what it said."""
    try:
        done = subprocess.run(limits.capped([str(a) for a in argv]), cwd=cwd, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=600)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise recomp.RecompError(f"{what} could not run: {error}") from error
    output = (done.stdout + done.stderr).strip()
    if done.returncode:
        raise recomp.RecompError(f"{what} failed:\n{output[-4000:]}")
    return output


def build(manifest, sources: dict[str, str], headers: dict[str, str], *, symbols: dict[str, str],
          game_header: str | None, tools: dict[str, Path], log=print) -> tuple[str, bytes]:
    """The mod as the file a recompiled port loads: (its name, `<id>.nrm`; its bytes). `manifest` and `symbols` are
    what `files` returned (the manifest names the symbol files); `sources` and `headers` the mod's `src/` and
    `include/`; `game_header` the project's shared header, which each file is compiled with as a port's build
    compiles it (unless it includes one itself); `tools` the installed TOOLS' programs."""
    if not sources:
        raise recomp.RecompError("This mod has no C to build: add a file to its src/")
    for name in [*sources, *headers]:
        if not _NAME.fullmatch(name) or ".." in name:
            raise recomp.RecompError(f"A mod's file is named with letters, digits, _ . and -: {name!r} isn't")
    zig = Path(tools["zig"])
    with tempfile.TemporaryDirectory(prefix="decomp-mod-") as tmp:
        work = Path(tmp)
        for folder in ("src", "include", "template", "game", "build", "out"):
            (work / folder).mkdir()
        template = {"modding.h": MODDING_H, options.HEADER: headers.get(options.HEADER, options.HEADER_TEXT)}
        for folder, texts in (("src", sources), ("include", headers), ("template", template),
                              ("game", {GAME_HEADER: game_header} if game_header else {})):
            for name, text in texts.items():
                (work / folder / name).write_text(text, encoding="utf-8")
        for name, text in symbols.items():
            if name.startswith(FOLDER + "/"):
                (work / name).parent.mkdir(exist_ok=True)
                (work / name).write_text(text, encoding="utf-8")
        (work / "mod.ld").write_text(LINKER_SCRIPT, encoding="utf-8")
        (work / "mod.toml").write_text(manifest.text(), encoding="utf-8")  # (its inputs: build/mod.elf, <id>.nrm)
        cache = str(work / "zig-cache")
        env = {**os.environ, "ZIG_GLOBAL_CACHE_DIR": cache, "ZIG_LOCAL_CACHE_DIR": cache}
        # modding.h is the template's whatever the mod's include/ holds (a copy of the native one would build a mod
        # with none of its sections), then the mod's headers, then the game's.
        includes = ["-I", "template", "-I", "include", "-I", "game", "-idirafter", zig.parent / "lib" / "include"]
        objects = []
        for name in sorted(sources):
            log(f"compiling src/{name} for MIPS")
            given = ["-include", GAME_HEADER] if game_header and not _INCLUDES_GAME.search(sources[name]) else []
            output = _run([zig, "clang", *CFLAGS, *includes, *given, f"src/{name}", "-c", "-o", f"build/{name}.o"],
                          work, env, f"Compiling src/{name}")
            for line in output.splitlines()[:40]:
                log(line)  # (warnings)
            objects.append(f"build/{name}.o")
        log("linking the mod")
        _run([zig, "ld.lld", *objects, *LDFLAGS, "-o", "build/mod.elf"], work, env, "Linking the mod")
        log(f"reading it against the game's reference symbols ({NAME}'s RecompModTool)")
        # RecompModTool ends by running the system's `zip`, which not every computer has, and says little when it is
        # missing. What it wrote before that is the mod: the three files are packed here instead, so a failure that
        # leaves all three is zip's, and any other is the mod's (an unknown function, a missing dependency).
        try:
            output = _run([tools["recompmodtool"], "mod.toml", "out"], work, env, "RecompModTool")
        except recomp.RecompError as error:
            if not all((work / "out" / name).is_file() for name in PACKED):
                raise
            output = str(error)
        if not all((work / "out" / name).is_file() for name in PACKED):
            raise recomp.RecompError("RecompModTool could not make the mod:\n" + (output[-4000:] or "it said nothing"))
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in PACKED:
                archive.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), (work / "out" / name).read_bytes(),
                                 zipfile.ZIP_DEFLATED)
        return f"{manifest.id}.nrm", packed.getvalue()
