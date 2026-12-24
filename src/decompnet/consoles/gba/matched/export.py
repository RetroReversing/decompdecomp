"""The matched build as something to keep and share, without decompdecomp (docs/PORTING.md, "GBA: export and options").

- "window": on macOS, an app (Apple Silicon and Intel) that plays in gba-recomp's own window.
- "app": a folder with gba-recomp, the library and a launcher (play.sh / play.bat), for this computer's system.

What is in it: the pinned gba-recomp release's program, the library of the project's matched C (matched/pipeline.py),
the project's options and the licences. Never the ROM, nor anything read from it that holds game data: the player's own
ROM is asked for, checked by its SHA-1 and read where it is, for every function without C and for the game's data. The
library is checked for the ROM's bytes before the export is handed over (`rom_bytes_in`), as a last guard.

The N64's export (port/wasm/export.py) is the model: the same folder names, the same way of keeping the ROM's path and
the saves in the player's own folder for the app, the same compiled launcher and ad-hoc signature.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
from pathlib import Path

from .... import toolchains
from ....network import NetworkError
from .. import recomp
from . import options

KINDS = {"window": "a Mac app in its own window", "app": "a folder with a launcher"}
# the Porting tab's Export card for this build (app/routes/projects.py); "mac": offered on a Mac only
CHOICES = [
    {"id": "window", "label": "Mac app (its own window)", "mac": True,
     "title": "An app for Apple Silicon and Intel Macs that plays the game in its own window, with sound, saves and "
              "gamepads. It asks for your ROM once, checks it, and keeps its save in your Application Support folder."},
    {"id": "app", "label": "Folder with a launcher", "mac": False,
     "title": "A folder with the program and play.sh (play.bat on Windows) for this computer's system: give it your ROM. "
              "The ROM isn't in it."},
]
INTRO = ("Plays the game with your matched C as it is now, and the ROM's own code for everything else, on a computer "
         "without decompdecomp. The ROM isn't in the export: the player chooses their own. Your selections are saved for "
         "this project.")
HINT = ("Choose the build mode Your matched C, the ROM for the rest to export: the ROM alone can't be exported, its "
        "translation is the game's own code.")
PACKING = "Packing the export"
# a run of the ROM this long, with at least this many different bytes, is game data and not a coincidence
RUN, VARIED = 32, 8


def folder(root: Path, kind: str) -> Path:
    return Path(root) / "build" / "gba-export" / kind


def rom_bytes_in(path: Path, image: bytes, run: int = RUN, step: int = 16, varied: int = VARIED) -> int | None:
    """Where in the ROM a stretch of `run` bytes that is also in the file at `path` begins, or None. The ROM is sampled every
    `step` bytes, so any shared stretch of `run + step - 1` bytes is found; stretches of few different bytes (zeros, fills)
    say nothing."""
    windows = {}
    for at in range(0, len(image) - run + 1, step):
        window = image[at:at + run]
        if len(set(window)) >= varied:
            windows.setdefault(window, at)
    data = Path(path).read_bytes()
    for i in range(len(data) - run + 1):
        if (at := windows.get(data[i:i + run])) is not None:
            return at
    return None


MAC_SCRIPT = r"""#!/bin/bash
# {name}: the game's matched C, played by gba-recomp with your own ROM. No ROM is in this app.
here="$(cd "$(dirname "$0")" && pwd)"
support="$HOME/Library/Application Support/{ident}"
mkdir -p "$support"
check() {{ [ -f "$1" ] && [ "$(/usr/bin/shasum -a 1 < "$1" | cut -d' ' -f1)" = "{sha1}" ]; }}
rom="$(cat "$support/rom-path" 2>/dev/null)"
while ! check "$rom"; do
  [ -f "$rom" ] && osascript -e 'display alert "That is not the ROM this game needs" message "It needs the ROM whose SHA-1 is {sha1}."' >/dev/null
  rom="$(osascript -e 'POSIX path of (choose file with prompt "Choose your ROM of {name}")' 2>/dev/null)" || exit 0
done
printf '%s' "$rom" > "$support/rom-path"
{run}"""

# shared by the Mac app and the folder's play.sh: `support` holds everything the game keeps, `rom` is checked
RUN_SCRIPT = r"""# gba-recomp gets a home of its own here: your own gba-recomp's settings and translations are neither read nor changed
home="$support/home"
if [ "$(uname)" = Darwin ]; then cache="$home/Library/Caches"; config="$home/Library/Application Support/gba-recomp"
else cache="$home/.cache"; config="$home/.config/gba-recomp"; fi
mkdir -p "$cache/gba-recomp/{rev}" "$config"
ln -sf "$here/{library}" "$cache/gba-recomp/{rev}/{sha256}-e{ext}"
# the project's options, once; what you change in the game's menu afterwards stays
if ! cat "$here/input.cfg" "$here/av.cfg" | cmp -s - "$support/options.seen"; then
  cp "$here/input.cfg" "$here/av.cfg" "$config/"
  cat "$here/input.cfg" "$here/av.cfg" > "$support/options.seen"
fi
ln -sfn "$rom" "$support/game.gba"   # (the save is game.sav, beside this link)
for v in $(env | sed -n -e 's/^\(RECOMP_[A-Z0-9_]*\)=.*/\1/p' -e 's/^\(GBA_RECOMP_[A-Z0-9_]*\)=.*/\1/p'); do unset "$v"; done
exec env HOME="$home" XDG_CACHE_HOME="$home/.cache" XDG_CONFIG_HOME="$home/.config" RECOMP_EWRAM=1 \
  DECOMP_GBA_ORIGINAL="{original}" "{program}" play "$support/game.gba" --status --no-bios > "$support/play.log" 2>&1
"""

SH_SCRIPT = r"""#!/bin/sh
# {name}: the game's matched C, played by gba-recomp with your own ROM. No ROM is here.
# Usage: ./play.sh path/to/rom.gba (it remembers the ROM).
here="$(cd "$(dirname "$0")" && pwd)"
if [ "$(uname)" = Darwin ]; then support="$HOME/Library/Application Support/{ident}"
else support="${{XDG_DATA_HOME:-$HOME/.local/share}}/{ident}"; fi
mkdir -p "$support"
rom="${{1:-$(cat "$support/rom-path" 2>/dev/null)}}"
if [ ! -f "$rom" ]; then echo "Usage: $0 path/to/your/rom.gba"; exit 2; fi
rom="$(cd "$(dirname "$rom")" && pwd)/$(basename "$rom")"
if command -v sha1sum >/dev/null 2>&1; then got="$(sha1sum < "$rom")"; else got="$(shasum -a 1 < "$rom")"; fi
if [ "${{got%% *}}" != "{sha1}" ]; then echo "That is not the ROM this game needs (its SHA-1 is {sha1})."; exit 1; fi
printf '%s' "$rom" > "$support/rom-path"
{run}"""

BAT_SCRIPT = r"""@echo off
rem {name}: the game's matched C, played by gba-recomp with your own ROM. No ROM is here.
rem Usage: play.bat path\to\rom.gba (it remembers the ROM).
set "here=%~dp0"
set "support=%APPDATA%\{ident}"
if not exist "%support%" mkdir "%support%"
set "rom=%~f1"
if "%~1"=="" if exist "%support%\rom-path.txt" set /p rom=<"%support%\rom-path.txt"
if not exist "%rom%" (echo Usage: play.bat path\to\your\rom.gba& exit /b 2)
certutil -hashfile "%rom%" SHA1 | findstr /i /x "{sha1}" >nul
if errorlevel 1 (echo That is not the ROM this game needs: its SHA-1 is {sha1}.& exit /b 1)
>"%support%\rom-path.txt" echo %rom%
set "cache=%LOCALAPPDATA%\gba-recomp\{rev}"
if not exist "%cache%" mkdir "%cache%"
copy /y "%here%{library}" "%cache%\{sha256}-e.dll" >nul
set "APPDATA=%support%\home"
if not exist "%APPDATA%\gba-recomp" mkdir "%APPDATA%\gba-recomp"
copy /y "%here%input.cfg" "%APPDATA%\gba-recomp\" >nul
copy /y "%here%av.cfg" "%APPDATA%\gba-recomp\" >nul
rem the save is game.sav, beside this link to your ROM (a copy where a link can't be made)
del "%support%\game.gba" 2>nul
mklink /h "%support%\game.gba" "%rom%" >nul 2>&1 || copy /y "%rom%" "%support%\game.gba" >nul
set RECOMP_EWRAM=1
set "DECOMP_GBA_ORIGINAL={original}"
"%here%recomp.exe" play "%support%\game.gba" --status --no-bios > "%support%\play.log" 2>&1
"""

README = """{name}
{underline}

Plays the game from its matched C, and from your own ROM for everything else. The ROM is not in here: you need your own
dump of the game, whose SHA-1 is {sha1}.

{how}

{saves}

Press Escape for the in-game menu (screen and sound), F11 for full screen. Default keys: arrows, Z (A), X (B), A (L),
S (R), Enter (Start), right Shift (Select), unless whoever exported this chose others. No BIOS file is needed.

Licences: the licenses folder.
"""

WABT_NOTICE = """The library holds code generated by wasm2c, and its runtime headers, from WABT, the WebAssembly Binary Toolkit
(https://github.com/WebAssembly/wabt), Copyright WebAssembly Community Group participants, Apache License 2.0
(LICENSE-APACHE in this folder has its text).
"""

OURS_NOTICE = """The library's glue (runtime.c) is part of decompdecomp (https://github.com/RetroReversing/decompdecomp), licensed
AGPL-3.0; its source is in src/decompnet/consoles/gba/matched/runtime.c there.
"""


def _licences(dest: Path, release: Path, program: Path) -> None:
    """gba-recomp's own licence texts and third-party notices as its release ships them, WABT's, ours, and the Rust crates
    linked into the program, by the names and versions the program itself records (its release carries no list)."""
    dest.mkdir(parents=True)
    for name in ("LICENSE-MIT", "LICENSE-APACHE", "THIRD-PARTY.md", "README-CLI.txt"):
        source = release / name
        if not source.is_file():
            raise NetworkError(f"gba-recomp's {name} is missing from its installed release, so nothing was exported: "
                               "reinstall gba-recomp in Setup.")
        shutil.copyfile(source, dest / f"gba-recomp-{name}")
    (dest / "WABT.txt").write_text(WABT_NOTICE, encoding="utf-8")
    (dest / "decompdecomp.txt").write_text(OURS_NOTICE, encoding="utf-8")
    crates = sorted({m.decode() for m in re.findall(rb"cargo[/\\]registry[/\\]src[/\\][^/\\]+[/\\]([\w.+-]+)",
                                                     program.read_bytes())})
    (dest / "gba-recomp-rust-crates.txt").write_text(
        "Rust crates linked into gba-recomp, as its program records them. Each is published on https://crates.io under "
        "the licence in its own package; gba-recomp's README says they are all MIT, Apache-2.0 or ISC.\n\n"
        + "".join(c + "\n" for c in crates), encoding="utf-8")


def package(dest: Path, kind: str, *, title: str, sha1: str, sha256: str, library: Path, program: Path, release: Path,
            chosen: dict | None, original=(), platform: str = sys.platform) -> Path:
    """Pack the built `library` and gba-recomp's `program` (from its `release` folder) into `dest` (replaced); returns what
    the player opens. Nothing here reads the ROM: only its two hashes go in."""
    from ....port.wasm import export as shared  # (the Mac bundle and its names, as the N64's)

    name, ident = shared._name(title), shared._ident(title)
    if kind not in KINDS:
        raise NetworkError(f"export as one of: {', '.join(KINDS)}")
    if kind == "window" and platform != "darwin":
        raise NetworkError("A Mac app is made on a Mac; here, export the folder with a launcher.")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    ext = library.suffix
    fields = {"name": name, "ident": ident, "sha1": sha1, "sha256": sha256, "ext": ext,
              "rev": recomp.CACHE_REV, "original": ",".join(f"{a:08x}" for a in sorted(original)), "library": library.name}

    def settings(where: Path):
        shared._write(where / "input.cfg", options.input_cfg(chosen))
        shared._write(where / "av.cfg", options.av_cfg(chosen))

    def readme(where: Path, how: str, saves: str, filename: str = "README.txt"):
        shared._write(where / filename, README.format(name=name, underline="=" * len(name), sha1=sha1, how=how, saves=saves))

    if kind == "window":
        app = dest / f"{name}.app"
        contents = app / "Contents"
        (contents / "MacOS").mkdir(parents=True)
        (contents / "Resources").mkdir()
        shutil.copy2(program, contents / "MacOS" / "recomp")
        shutil.copy2(library, contents / "Resources" / library.name)
        settings(contents / "Resources")
        _licences(contents / "Resources" / "licenses", release, program)
        run = RUN_SCRIPT.format(program="$here/../MacOS/recomp", **fields)
        shared._write(contents / "Resources" / "play.sh", MAC_SCRIPT.format(run=run, **fields), executable=True)
        shared._write(contents / "Info.plist", shared.PLIST.format(title=name, ident=ident, program="play"))
        heading = f"{name} for macOS"
        shared._write(dest / "How to open on a Mac.txt",
                      shared.MAC_HOW_TO_OPEN.format(title=name, name=name, underline="=" * len(heading)))
        readme(dest, f"Open {name}.app: it asks for your ROM the first time.",
               f"Its save is game.sav in ~/Library/Application Support/{ident}.")
        if platform == sys.platform:
            shared._mac_stub(contents / "MacOS" / "play")
            shared._sign(app, [contents / "MacOS" / "recomp", contents / "Resources" / library.name])
        else:  # packed elsewhere (tests)
            shutil.copy2(contents / "Resources" / "play.sh", contents / "MacOS" / "play")
        return app
    binary = "recomp.exe" if platform == "win32" else "recomp"
    shutil.copy2(program, dest / binary)
    shutil.copy2(library, dest / library.name)
    settings(dest)
    _licences(dest / "licenses", release, program)
    if platform == "win32":
        shared._write(dest / "play.bat", BAT_SCRIPT.format(**fields))
        readme(dest, "Run: play.bat path\\to\\your\\rom.gba (it remembers the ROM).",
               f"The save is game.sav in %APPDATA%\\{ident}.")
        return dest / "play.bat"
    run = RUN_SCRIPT.format(program="$here/recomp", **fields)
    shared._write(dest / "play.sh", SH_SCRIPT.format(run=run, **fields), executable=True)
    place = f"~/Library/Application Support/{ident}" if platform == "darwin" else f"~/.local/share/{ident}"
    readme(dest, "Run: ./play.sh path/to/your/rom.gba (it remembers the ROM).", f"The save is game.sav in {place}.")
    return dest / "play.sh"


def export(net, slug: str, kind: str, log=print) -> dict:
    """Build the project's matched C (only what changed) and export it as `kind` into build/gba-export/<kind> (replaced):
    {"kind", "folder", "path" (what to open), "files", "bytes", "instructions"}."""
    from ....app import matched_play
    from ....app.recompile import build_turn

    if kind not in KINDS:
        raise NetworkError(f"export as one of: {', '.join(KINDS)}")
    if kind == "window" and sys.platform != "darwin":
        raise NetworkError("A Mac app is made on a Mac; here, export the folder with a launcher.")
    with net.progress.view():
        proj = net.project_row(slug, sync=False)
        console = net.console(proj)
        kit, cfg = console.matched_build, net.cfg(proj)
    root = Path(proj["root"])
    work = root / "build" / "gba-export" / "work"
    cancel = getattr(log, "cancel_event", None)
    stop = cancel.is_set if cancel else lambda: False
    steps = len(kit.STEPS) + 1

    def step(phase, done=None, total=None):
        number = kit.STEPS.index(phase) + 1 if phase in kit.STEPS else steps
        getattr(log, "progress", lambda value: None)(
            {"phase": phase, "step": number, "steps": steps, **({"done": done, "total": total} if total else {})})
        if not done:
            log(phase)

    release = toolchains.ensure(kit.TOOL, log=log)
    (root / "build" / "gba-export").mkdir(parents=True, exist_ok=True)
    (root / "build" / "gba-export" / ".gitignore").write_text("*\n", encoding="utf-8")  # built from the game: never committed
    program = toolchains.binary(kit.TOOL)
    with build_turn(work, log, stop, resource="matched build export", slug=slug):
        with net.progress.view():
            inputs = matched_play._inputs(net, proj, console)
        if not inputs["functions"]:
            raise NetworkError("No function is matched yet, so there is no C to export.")
        library = work / f"matched{kit.library(work).suffix}"
        try:
            summary = kit.build(inputs["functions"], inputs["total"], inputs["address"], inputs["thumb"], inputs["image"],
                                work, log, stop, step, target=library, universal=True)
        except (kit.BuildError, toolchains.ToolchainError) as error:
            raise NetworkError(str(error)) from None
        step(PACKING)
        if (at := rom_bytes_in(library, inputs["image"])) is not None:
            raise NetworkError(f"The built library holds bytes of the ROM (from offset 0x{at:X}): some matched C carries "
                               "the game's data itself. Nothing was exported.")
        off = matched_play.original(root)
        dest = folder(root, kind)
        chosen = options.read(net, slug)
        path = package(dest, kind, title=cfg.get("rom", {}).get("title") or slug,
                       sha1=hashlib.sha1(inputs["image"]).hexdigest(), sha256=hashlib.sha256(inputs["image"]).hexdigest(),
                       library=library, program=program, release=release, chosen=chosen,
                       original=[f["vram"] for f in summary["built"] if f["name"] in off])
    files = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file() and not p.is_symlink())
    size = sum((dest / f).stat().st_size for f in files)
    ran = len(summary["built"]) - sum(1 for f in summary["built"] if f["name"] in off)
    log(f"exported {KINDS[kind]} to {path} ({len(files)} files, {size / 1e6:.1f} MB); {ran:,} of the game's "
        f"{summary['functions']:,} functions run from your C. The ROM isn't in it: the player chooses their own")
    instructions = ([f"Open {path} to play: it asks for your ROM the first time and checks it is the same one."]
                    if kind == "window" else
                    [f"Run {path.name} in {dest} with the path of your ROM; it remembers it."])
    if sys.platform == "darwin":
        instructions.append("On another Mac, the first open needs Control-click > Open (or System Settings > Privacy & "
                            "Security > Open Anyway): the app isn't signed by an Apple developer.")
    return {"kind": kind, "folder": str(dest), "path": str(path), "files": files, "bytes": size, "instructions": instructions}


def export_selected(net, slug: str, selected: list[str], log) -> dict:
    from ....port.wasm import export as shared
    return shared.export_selected(net, slug, selected, log, names=KINDS,
                                  one=lambda net, slug, kind, log: export(net, slug, kind, log))


def target_selection(value) -> list[str]:
    if not isinstance(value, list) or any(item not in KINDS for item in value):
        raise ValueError("Choose export targets from the Porting panel.")
    return list(dict.fromkeys(value))
