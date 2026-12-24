"""SN Systems' ProDG for Game Boy Advance, the user's own copy: SN's builds of GCC 2.95.2 (C and C++, Thumb and ARM),
which some Game Boy Advance games were built with instead of Nintendo's agbcc (GCC 2.9-arm-000512). Read from version
1.10 (August 2001), whose compilers call themselves "2.95.2 SN BUILD v1.02 for Gameboy Advance". Those GNU compilers are also a pinned pack
(toolchains.toml, prodg-gba-2.95.2), so this kit is for another version, or for using a copy one has.

A copy is the folder that holds the compilers and their headers, in either layout:
- installed: `bin` and `include` ("C:\\Program Files\\SN Systems\\AGB");
- the installer's cabinets unpacked without running it (7zz, then unshield): `Build_Tools_Bin`, `Build_Tools_Include`.

How it runs: SN's driver (agbcc.exe) checks a user licence that no longer exists, so it isn't run. The compilers are
(cc1thm, cc1arm and their C++ twins, Windows programs run through wibo), between the Arm GNU toolchain's preprocessor
and assembler as the agbcc pack does, with the macros the driver defined. SN's assembler (AGBAs) fills the bytes an
`.align` skips with zeros where GNU's puts a Thumb `nop` (46C0), before a literal pool for one, and the compiler writes
the `.align` without a fill: it's added on the way (`, 0`), so the code's bytes are AGBAs' (tests/test_kits.py compares
them). AGBAs itself isn't used: it marks Thumb functions with a symbol type of its time (STT_ARM_TFUNC) that today's
tools, the judge's reader among them, don't take for functions.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from . import Kit, OwnCompiler, find

LAYOUTS = (("bin", "include"), ("Build_Tools_Bin", "Build_Tools_Include"))
_BUILD = re.compile(rb"SN BUILD v(\d+(?:\.\d+)+) for Gameboy Advance")
_COMMON = "-D__GNUC__=2 -D__GNUC_MINOR__=95 -D__CHAR_SIGNED__ -D__EXTENSIONS__ -D__AGB -D__AGB__ -DAGB"
# what the driver defines for each: (its C compiler, its C++ one, its macros)
MODES = {"": ("cc1thm.exe", "cc1plthm.exe", "-D_THUMBEL -DSN_TARGET_AGB_THUMB -D__thumb -D__thumb__ -Dthumb"),
         "-arm": ("cc1arm.exe", "cc1plarm.exe", "-D_ARMEL -DSN_TARGET_AGB_ARM -D__arm -D__arm__ -Darm")}


def command(bin_: str, include: str, mode: str = "", c: str = "", cxx: str = "",
            native: bool = False) -> tuple[str, ...]:
    """The compile as one command: preprocess, compile (C, or C++ for a .cpp), give each .align its fill, assemble.
    `mode`: which of MODES; `c` and `cxx`: its compilers' names as a copy spells them. The pinned pack of the same
    compilers (toolchains.toml, prodg-gba-2.95.2) runs by it too, with `native`: the versions made for
    a Mac when it was installed (consoles/gba/prodg_native), where there is one, and the original when it's missing or gives up (status 97)."""
    own_c, own_cxx, macros = MODES[mode]
    c, cxx = c or own_c, cxx or own_cxx
    program, arguments = f'"{{tc}}/{bin_}/$cc"', '-quiet "$@" "$obj.i" -o "$obj.s"'
    run = f'"{{tc:wibo}}/wibo" {program} {arguments}'
    if native:
        run = (f'{{ native="{{tc}}/{bin_}/${{cc%.exe}}-native"; status=97; '
               f'if [ -x "$native" ]; then "$native" {program} {arguments}; status=$?; fi; '
               f'if [ $status -eq 97 ]; then {run}; else [ $status -eq 0 ]; fi; }}')
    script = (
        'src="$1"; obj="$2"; inc="$3"; shift 3; '
        f'case "$src" in *.cpp) cc={cxx}; lang=c++; gnug=-D__GNUG__=2 ;; *) cc={c}; lang=c; gnug= ;; esac; '
        f'"{{tc:arm-gnu}}/bin/arm-none-eabi-cpp" -x $lang -nostdinc -undef {_COMMON} {macros} $gnug '
        f'-I "$inc" -I "{{tc}}/{include}" "$src" -o "$obj.i" && '
        f'{run} && '
        'sed "s/^\\([[:space:]]*\\.align[[:space:]]*[0-9][0-9]*\\).*/\\1, 0/" "$obj.s" > "$obj.fill.s" && '
        '"{tc:arm-gnu}/bin/arm-none-eabi-as" -mcpu=arm7tdmi -o "$obj" "$obj.fill.s"')
    return ("/bin/sh", "-c", script, "prodg-gba", "{src}", "{obj}", "{include}", "{flags}")


class ProdgGba(Kit):
    id = "prodg-gba"
    name = "SN Systems ProDG for Game Boy Advance (your own copy)"
    platform = "Game Boy Advance"
    description = ("SN Systems' GCC 2.95.2 for Game Boy Advance, C and C++, Thumb and ARM: games built with ProDG "
                   "rather than Nintendo's compiler. Give the folder ProDG is installed in (the one holding bin and "
                   "include), or its unpacked installer's.")
    files = ("bin/cc1thm.exe",)
    places = ("AGB", "SN Systems/AGB", "files", "ProDGforAGBv110/files")
    known_files = tuple(f"{bin_}/cc1thm.exe" for bin_, _ in LAYOUTS)
    known = {"826cea4d8d4e888541a478f744b2a3f0932641815d7d1c8ab7d00664f2c79755":
             "ProDG for Game Boy Advance 1.10 (GCC 2.95.2 SN BUILD v1.02)"}

    @staticmethod
    def _layout(folder: Path) -> tuple[str, str] | None:
        """The names of a copy's programs' and headers' folders, as they're spelled there (a Linux disk minds)."""
        for bin_, include in LAYOUTS:
            if (exe := find(folder, f"{bin_}/cc1thm.exe")) is not None:
                headers = find(folder, include, dirs=True)
                return exe.parent.name, headers.name if headers else include
        return None

    def locate(self, folder: Path) -> Path | None:
        for base in (folder, *(folder / p for p in self.places)):
            try:
                if self._layout(base) is not None:
                    return base.resolve()
            except OSError:
                continue
        return None

    def build(self, folder: Path) -> str | None:
        """The build its Thumb compiler names ("1.02")."""
        layout = self._layout(folder)
        exe = find(folder, f"{layout[0]}/cc1thm.exe") if layout else None
        found = _BUILD.search(exe.read_bytes()) if exe else None
        return found.group(1).decode() if found else None

    def compilers(self, folder: Path) -> list[OwnCompiler]:
        layout = self._layout(folder)
        if layout is None:
            return []
        bin_, include = layout
        thumb = find(folder, f"{bin_}/cc1thm.exe")
        digest = hashlib.sha256(thumb.read_bytes()).hexdigest()
        build = self.build(folder)
        # (another program that calls itself the same build, or names none, is told by its hash)
        tag = build if build and digest in self.known else "-".join(filter(None, (build, digest[:8])))
        out = []
        for suffix, (c, cxx, _) in MODES.items():
            exe, plus = find(folder, f"{bin_}/{c}"), find(folder, f"{bin_}/{cxx}")
            if exe is None:
                continue
            code = "ARM" if suffix else "Thumb"
            out.append(OwnCompiler(
                f"{self.id}-{tag}{suffix}", f"ProDG GCC 2.95.2 (SN {build or 'unknown build'}, {code}, your copy)", exe,
                (folder / include,), build=build or "", root=folder.resolve(), flags=("-mthumb-interwork", "-O2"),
                cmd=command(bin_, include, suffix, exe.name, (plus or exe).name), requires=("arm-gnu", "wibo"),
                cplusplus=plus is not None))
        return out


PRODG_GBA = ProdgGba()
