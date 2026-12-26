"""Game Boy Advance: the ARM7TDMI (ARM and Thumb, little-endian), agbcc (pret's rebuild of the GCC 2.95-era compiler
most GBA games used), ROM mode.

- header.py: the cartridge's header: the ARM branch at 0, the fixed 0x96 at 0xB2 and the complement checksum at
  0xBD; its title, game code, region and version.
- guides/gba.md: what agents read about matching GBA code, `guides/agbcc.md` about the compiler's habits.

Its demo game is projects/demo-gba (the Demo Quest game built with agbcc, with a blank logo and a computed header
checksum; its built ROM isn't committed).

- split.py: luvdis (with luvdis_run.py and candidates.py) finds the functions, and names the code nothing calls
  directly; a function's assembly, bytes, Thumb/ARM mode and references come from it, and it cuts/adds functions at
  Thumb's 2-byte boundaries. luvdis only reads Thumb: ARM functions are found by their prologue in what it left
  (and read to their return), listed by split.py itself; hand-written ones are set aside (arch/arm.hand_written).
- missed.py: the split's last step: functions luvdis left out or cut short, found by following calls, pointers and what
  stands between the others (ARM ones that save nothing too), and starts that are inside another function. Add missed
  functions and Check again run it on a project that exists, and a split or a moved end is read by it too.
- libgcc.py: agbcc's and GCC 3.0's division routines and __muldi3, told by their bytes, so a candidate's `/` and `%` link to the game's copies.
- sdk_library.py: Nintendo's SDK functions and the compiler's runtime, told by their bytes with no SDK on the user's
  computer (sdk_signatures.tsv: hashes and names, made by tools/gba_sdk_signatures.py), or by their place in a whole
  library object; named and set aside on import and by Check again (app/sdk_assembly.py). The published third-party
  libraries' own assembly is told the same way (third_party_signatures.tsv, tools/gba_third_party_signatures.py), and
  so are GAX's functions (gax_signatures.tsv, tools/gba_gax_signatures.py).
- third_party.py: how the third-party libraries GBA games license name themselves in the cartridge.
- profile_probes.py: the per-function compiler profiles its open functions are judged under automatically (GCC 2.96 for
  register and order rows, the other agbcc build for near misses).
- jump_tables.py: a switch's arms, which luvdis writes as `.byte` rows, disassembled for drafts and briefs.
- export.py, export_build.py: luvdis assembly for the functions still in assembly, the matched C built with agbcc, and
  a tree whose build rebuilds the cartridge byte for byte. Its objdiff.json (one unit per function, the target object
  made by `build.py targets`) lets a repository sync report progress to ByteMatch like an N64 one; an older export is
  migrated by `export.migrate_export` through app/build_tools.py.
- emulator/: the reference emulator (mGBA's core, built from source), its `Console.emulator` part: the user's ROM run
  headless with memory dumps, pictures, breakpoints and write watches, independent of gba-recomp.
- behaviour.py: the `Console.behaviour` part: a recorded call replayed on the ROM's code and on the matched C.
- shiftability.py: the `Console.shiftability` part: a shifted build of the export beside the original in the emulator.
- recomp.py: gba-recomp, its `Console.recompiler` part: the game's own instructions as C, compiled and played.
- discover.py: the functions gba-recomp reached that the split doesn't list, offered only with proof of an entry.
- matched/: the `Console.matched_build` part: the project's matched C compiled for this computer and played inside
  gba-recomp's machine, which runs the ROM's own code for everything else; and a player with no window for checks.
- accuracy.py: the `Console.accuracy` part: Check pictures, state and sound, your C against mGBA with the ROM alone as control.
- native/: the `Console.native_port` part: the project's C compiled for this 64-bit computer, with mGBA's hardware model
  around it and no emulated processor; and what is still missing before a game can link.
- The ARM/Thumb judge is arch/arm.py's (`ArmTarget`, `link`): each candidate is linked at its ROM address and compared
  byte for byte. The Deep Permuter's misses are scored in the gateway (gateway/src/deep_arm.rs, `rust_deep_judge`).

Compilers: camelot-gcc (the patched GCC 2.96 of Camelot's role-playing games, ARM and Thumb), alchemy-gcc (the Alchemy
decompilation's GCC 2.96, with alchemy-gcc-arm for its ARM code), gcc-3.0-gba (GCC 3.0, ARM and Thumb), gcc-arm-000512 (the Cygnus compiler agbcc is rebuilt
from), agbcp (C++), the variants decompilations patch (agbcc-2003, agbcc_arm_patched, agbcp-patched with old_agbcp
and agbcp_arm_patched, egcs-gba-cpp; their patches are in patches/gba/), agbcc, old_agbcc for the parts built with the older build (compiler ranges, found by matches and the
judge's survey), and agbcc_arm for ARM functions (ranges set when they're split). prodg-gba-2.95.2 and
prodg-gba-2.95.2-arm are SN Systems' GCC 2.95.2 from ProDG; another version runs from the user's copy (kits/prodggba.py).

Not yet (ROADMAP.md): ARM look-alikes/twins, the permuter's GBA weights, C++ classes and struct layouts, and GBA debug symbols.
"""

from __future__ import annotations

import json
from pathlib import Path

from ... import arch as processors
from ...arch import arm as arm_processor
from ...rom import Picked, RomError
from .. import BETA, EXPORT, ROM, Compiler, Console
from . import (
    accuracy,
    behaviour,
    emulator,
    libgcc,
    matched,
    native,
    profile_probes,
    recomp,
    sdk_library,
    shiftability,
    third_party,
)

MAX_SIZE = 32 << 20  # the cartridge address space (0x08000000-0x0A000000)


class GameBoyAdvance(Console):
    id = "gba"
    name = "Game Boy Advance"
    short = "GBA"
    status = BETA  # its demo builds; no real game has been split and rebuilt byte for byte yet
    arch = "arm"
    rust_deep_judge = "arm"  # gateway/src/deep_arm.rs
    build_sync_exports = True  # (the sync's standalone layout check reads MIPS objects only)
    big_endian = False
    code_alignment = 2  # Thumb
    mode = ROM
    layout = "luvdis"
    compilers = (
        Compiler("agbcc", "agbcc", "most Game Boy Advance games (pret's rebuild of GCC 2.95)", guess="AGBCC"),
        Compiler("old_agbcc", "old_agbcc", "some early games, and Nintendo's SDK sound and flash code"),
        Compiler("agbcc_arm", "agbcc_arm", "functions built as ARM code; the others only make Thumb"),
        Compiler("camelot-gcc", "GCC 2.96 (Camelot)", "Camelot's GBA role-playing games (their own patched GCC)"),
        Compiler("gcc-3.0-gba", "GCC 3.0 (arm-agb)", "some later games built with GCC 3.0, ARM and Thumb"),
        Compiler("agbcc-fe8j", "agbcc (FE8J build)", "one Japanese strategy role-playing game's release"),
        Compiler("prodg-gba-2.95.2", "ProDG GCC 2.95.2", "GBA games built with SN Systems' ProDG, C or C++"),
        Compiler("prodg-gba-2.95.2-arm", "ProDG GCC 2.95.2 (ARM)", "ARM functions of games built with ProDG"),
        Compiler("gcc-arm-000512", "GCC 2.9 (arm-000512)", "a few early games, where agbcc and old_agbcc don't match"),
        Compiler("alchemy-gcc", "GCC 2.96 (Alchemy)", "Camelot's role-playing games, with a Game Boy Advance tune"),
        Compiler("alchemy-gcc-arm", "GCC 2.95.2 ARM (Alchemy)", "the ARM code of the games Alchemy's GCC builds"),
        # compilers as particular decompilations patch them: each off-switch leaves the compiler it came from
        Compiler("agbcc-2003", "agbcc (2003 patch)", "games built with -f2003-patch, a later fix in agbcc's combine pass"),
        Compiler("agbcc_arm_patched", "agbcc_arm (patched)", "ARM code from a later build of agbcc_arm, per option"),
        Compiler("agbcp-patched", "agbcp (patched)", "C++ games needing agbcc's -fprologue-bugfix", automatic=False),
        Compiler("old_agbcp", "old_agbcp", "C++ built with old_agbcc's code generator", automatic=False),
        Compiler("agbcp_arm_patched", "agbcp ARM (patched)", "ARM functions written in C++", automatic=False),
        Compiler("egcs-gba-cpp", "EGCS C++ on agbcc", "C++ games agbcp doesn't match (EGCS 1.1.2's front end)", automatic=False),
        # a game written partly in C++ gives that code a compiler profile of its own. Not in routine comparisons, like
        # the N64's C++ compilers: it builds every source as C++, and most C drafts aren't valid C++
        Compiler("agbcp", "agbcp (C++)", "GBA games written in C++ (agbcc's C++ frontend with STLport)", automatic=False),
    )
    # another build of one of its compilers, the user's (kits/owncompiler.py), and SN Systems' ProDG (kits/prodggba.py)
    kits = ("own-gba", "prodg-gba")
    guides = ("arm", "gba")
    compiler_guide = "agbcc"
    sdk_subjects = {
        "audio": r"m4a\w+|MPlay\w+|ply_\w+|Sound(?:Init|Main|Mode|Clear|VSync|DriverInit)\w*|GAX\w*",
        "graphics": r"(?:Bg|Obj)AffineSet|(?:LZ77|RL|Huff)UnCompVram"}
    split_functions = ("sub_", "func_")  # luvdis's names
    m2c = "gba-gcc"  # m2c's GBA target, whose compiler defaults to gcc (seeds.m2c_target adds "-c")
    # ROM (0x08000000), EWRAM and IWRAM: words in this range are read as addresses
    ram = (0x02000000, 0x0A000000)
    demo = "demo-gba"
    demo_tools = ("agbcc", "arm-gnu", "luvdis")
    # the compiler map too: ARM has no code habits to read, so it goes by matches and the judge's survey
    own_features = frozenset({EXPORT, processors.COMPILER_MAP})
    emulator = emulator  # watching, the function trace and playthroughs, and the checks below
    accuracy = accuracy
    recompiler = recomp
    matched_build = matched
    native_port = native
    emulator_checks = frozenset(("behaviour", "call_hints", "pictures", "state", "sound", "shiftability"))
    behaviour = behaviour
    shiftability = shiftability

    def fix_rom_checksum(self, image: bytes) -> bytes:
        from . import header

        fixed = bytearray(image)
        fixed[header.CHECKSUM] = header.checksum(image)
        return bytes(fixed)

    packs = (("mgba", "runs your GBA game headless to watch what it does; built from pinned source"),)
    as_flags = ("-mcpu=arm7tdmi",)
    image_ext = ".gba"
    asm_preamble = '.syntax unified\n.text\n'

    # the logo is Nintendo's, and the console checks the rest before it starts the game (header.py)
    rom_header = ((0, 0xC0, "Cartridge header: start-up branch, logo, title, codes and checksum"),)

    def loose_bytes(self, image, start, end):
        """The halfword that aligns a function, or Thumb code from a function's first instruction to a return. A cheat
        cartridge copies 16-byte routines to RAM from between its functions, and nothing calls them where they are."""
        from . import candidates

        code = image[start:end]
        if len(code) == 2 and processors.get("thumb").is_padding(code, False):
            return "padding"
        found = candidates.opens(image, start) and candidates.plausible_function(image, start, end - start)
        return "code" if found else None

    def asset_regions(self, image, *, context=None, check=lambda: None, progress=lambda _: None):
        from decompassets import gba

        return gba.regions(image, check=check)

    def asset_preview(self, data, asset, selection):
        from decompassets import gba

        return gba.preview(data, asset, selection)

    def sniff(self, head: bytes, file) -> bool:
        from . import header

        return header.is_gba(head)

    def release_key(self, rom: dict) -> str | None:
        # A game code's last letter is its region's (AXVE and AXVP: one game).
        code = rom.get("game_code") or ""
        return code[:3] if len(code) == 4 and code[:3].isalnum() else None

    def read_game(self, file, name: str = "") -> Picked:
        """The cartridge to split; a GBA ROM is at most 32 MiB, so it's read whole."""
        data = Path(file).read_bytes() if isinstance(file, (str, Path)) else bytes(file)
        if len(data) > MAX_SIZE:
            raise RomError(f"this file is {len(data) // (1 << 20)} MiB, larger than any Game Boy Advance cartridge "
                           "(32 MiB): is it another console's ROM or a padded dump?")
        from . import header

        name = name or (Path(file).name if isinstance(file, (str, Path)) else "")
        return Picked(self.id, data, "rom.gba", header.read_info(data, name), False)

    def initial_compiler_ranges(self, functions: list, compiler: dict) -> list[dict]:
        """agbcc and old_agbcc only make Thumb: each run of ARM functions gets a range built with agbcc_arm, or
        their drafts and matches could never succeed. (A user's own compiler may build both: left alone.)"""
        toolchain = compiler.get("toolchain")
        own_arm = f"{toolchain}-arm"  # ProDG's Thumb compiler has its ARM one beside it, by this name (kits/prodggba.py)
        if toolchain == "alchemy-gcc":  # its ARM compiler is an older GCC, which takes its own flags, not the Thumb ones
            arm, flags = own_arm, self.default_flags(own_arm, 0)
        elif any(c.id == own_arm for c in self.compilers):
            arm, flags = own_arm, compiler.get("flags") or self.default_flags(own_arm, 0)
        elif toolchain not in ("agbcc", "old_agbcc", "agbcc-fe8j", "camelot-gcc", "gcc-3.0-gba", "gcc-arm-000512",
                               "agbcc-2003"):
            return []
        # Camelot's GCC and GCC 3.0 build both: the project's flags without -mthumb. agbcc's ARM compiler is a
        # program of its own
        elif toolchain in ("camelot-gcc", "gcc-3.0-gba"):
            arm, flags = toolchain, [f for f in compiler.get("flags") or self.default_flags(toolchain, 0) if f != "-mthumb"]
        else:
            arm, flags = "agbcc_arm", self.default_flags("agbcc_arm", 0)
        ranges, run = [], None
        for fn in sorted(functions, key=lambda f: f.vram):
            if getattr(fn, "asm_only", False) and not self.function_meta(fn)["thumb"]:
                continue  # hand-written (the startup code): nothing compiles it
            if self.function_meta(fn)["thumb"]:
                run = None
            elif run:
                run["end"] = fn.vram + fn.size
            else:
                run = {"start": fn.vram, "end": fn.vram + fn.size, "toolchain": arm, "flags": list(flags)}
                ranges.append(run)
        return ranges

    def profile_probes(self, facts):
        return profile_probes.probes(facts)

    # A candidate's `/`, a structure copy's memcpy and its own calls by an SDK name link to the game's copies.
    support_sizes = tuple(sorted({*sdk_library.sizes(), libgcc.VENEER}))

    def support_identity(self, code: bytes) -> str | None:
        found = sdk_library.identify(code)
        return found["name"] if found else None

    def support_entry(self, code: bytes, address: int) -> int | None:
        return libgcc.veneer_target(code, address)

    sdk_assembly_sizes = sdk_library.sizes()

    def sdk_assembly_identity(self, code: bytes, big_endian: bool = False) -> dict | None:
        return None if big_endian else sdk_library.identify(code)

    third_party_markers = third_party.MARKERS

    sdk_names_replace = True
    sdk_former_names = frozenset(("_call_via_r10", "_call_via_r11", "_call_via_r12"))  # libgcc's are _call_via_sl, fp, ip

    def sdk_placed_identities(self, net, proj) -> dict[int, dict]:
        return sdk_library.placed_in(net, proj)

    def sdk_placed_names(self, functions, read) -> dict[int, str]:
        found = sdk_library.placed([(address, address, code) for address, code in functions], read)
        return {address: hit["name"] for address, hit in found.items()}

    def scan_sdk(self, net, proj, job=None) -> None:
        sdk_library.record(net, proj)

    def asm_reason(self, code: bytes) -> str | None:
        """The processor's reasons, and for ARM functions (told by their opening push: the callers pass no mode) the
        hand-written routines that save what they use."""
        return arm_processor.hand_written(code) or super().asm_reason(code)

    def split_address(self, name: str) -> int | None:
        address = super().split_address(name)
        return None if address is None else address & ~1  # a pointer to Thumb code is odd, the function isn't

    def spells_calls_to(self, name: str) -> bool:
        from .split import is_thunk

        return is_thunk(name)

    def code_listing(self, asm: str, name_at, fn=None) -> str:
        from .jump_tables import switch_listing

        code, address, entries = b"", 0, ()
        if fn is not None and {"target", "vram", "meta"} <= set(fn.keys()) and fn["target"]:
            code, address = bytes(fn["target"]), fn["vram"]
            entries = [p["vram"] for p in json.loads(fn["meta"] or "{}").get("joined_from") or []]
        return switch_listing(asm, name_at, code, address, entries)

    def draft_call_names(self, asm: str, name_at, fn=None) -> str:
        from .split import label_calls, thunk_calls

        return thunk_calls(label_calls(self.code_listing(asm, name_at, fn)), name_at)

    def split_game(self, workdir: Path, picked: Picked, *, symbols: list[str] | None = None, log=print):
        """luvdis finds the functions; the candidate pass adds the code nothing calls directly (split.py)."""
        from . import split

        return split.split_result(workdir / picked.filename, workdir, log=log)

    def function_insns(self, fn) -> int:
        return fn.n_insns if hasattr(fn, "n_insns") else fn.get("n_insns") or 1

    def function_asm(self, fn) -> str:
        return fn.asm if hasattr(fn, "asm") else fn["asm"]

    def listing_instructions(self, fn) -> list[tuple[int, str]]:
        from .split import _stored_mode, listing_instructions

        return listing_instructions(fn["asm"] or "", fn["vram"], _stored_mode(dict(fn)))

    def function_meta(self, fn) -> dict:
        """The mode a function's row keeps: the judge and twins need Thumb or ARM per function, not per console."""
        from .split import _stored_mode

        return {"thumb": fn.thumb if hasattr(fn, "thumb") else _stored_mode(dict(fn))}

    def function_status(self, fn) -> str:
        return "asm" if (fn.asm_only if hasattr(fn, "asm_only") else False) else "open"

    def instruction_size(self, fn) -> int:
        return 2 if self.function_meta(fn)["thumb"] else 4

    def function_from_row(self, row):
        from .split import function_from_row

        return function_from_row(row)

    def parse_function(self, name: str, text: str, segment: str):
        from .split import parse_function

        return parse_function(name, text, segment)

    def split_function(self, fn, at: int, new_name: str):
        from .split import split_function

        return split_function(fn, at, new_name)

    def split_tail(self, rom: bytes, fn: dict, at: int, limit: int, new_name: str):
        from .split import split_tail

        return split_tail(rom, fn, at, limit, new_name)

    def extended_function(self, rom: bytes, fn: dict, end: int):
        from .split import extended_function

        return extended_function(rom, fn, end)

    def split_note(self, fn) -> str:
        """A function split before the alignment after a final `b` was left out still ends in it, and no C has it."""
        from .candidates import padding_after_branch

        row = dict(fn)
        code = bytes(row.get("target") or b"")
        if not self.function_meta(fn)["thumb"] or padding_after_branch(code, row["vram"]) is None:
            return ""
        at = row["vram"] + len(code) - 2
        return (f"Cut off the last halfword before anything else: split_function at 0x{at:08X}. It only aligns the next "
                "function, no compiled C has it, so this function cannot be exact while it holds it.")

    def function_at(self, rom: bytes, addr: int, limit: int, name: str, **_):
        from .split import function_at

        return function_at(rom, addr, limit, name)

    def unlisted_functions(self, image: bytes, listed: list[dict], check=lambda: None) -> dict:
        from .missed import unlisted

        return unlisted(image, [(r["vram"], r["vram"] + r["size"], self.function_meta(r)["thumb"]) for r in listed], check)

    def discovery_alignment(self, entry: dict) -> int:
        return 2 if entry.get("thumb") else 4

    def discovered_function(self, image: bytes, offset: int, size: int, vram: int, name: str, segment: str,
                            entry: dict):
        from .split import discovered_function

        return discovered_function(image, offset, size, name, segment, bool(entry["thumb"]))

    def discovered_listing(self, image: bytes, offset: int, size: int, vram: int, name: str, segment: str,
                           entry: dict) -> list[str]:
        from ...arch import arm_flow

        facts = arm_flow.boundary_facts(image[offset:offset + size], vram, False, bool(entry["thumb"]))
        return [f"{'Thumb' if entry['thumb'] else 'ARM'} code"] + [
            f"{line['address']:08X}  {line['instruction']}" for line in facts["lines"]]

    def join_saved_functions(self, rows: list[dict], start: int, end: int, read):
        from .split import join_saved_functions

        return join_saved_functions(rows, start, end, read)

    def listing(self, row: dict) -> str:
        from .split import listing

        return listing(row)

    def target_from_split(self, fn, resolve, big_endian: bool, gp: int):
        from ...arch.arm import ArmTarget

        return ArmTarget(fn.name, fn.vram, fn.code, fn.thumb, fn.refs or [])

    def target_from_row(self, fn: dict, cfg: dict):
        from ...arch.arm import ArmTarget
        from .split import _stored_mode

        # Resolve the mode the same way target_arch does (_stored_mode: meta, else the asm func-start macro). A
        # meta-less ARM row must not fall back to Thumb here, or its ARM bytes get disassembled as Thumb downstream.
        return ArmTarget(fn["name"], fn["vram"], fn["target"], _stored_mode(dict(fn)),
                         ArmTarget.relocs_from_json(json.loads(fn["relocs"] or "[]")))

    def target_object(self, fn: dict, cfg: dict, symbols):
        from ...arch.arm import canonical_target

        return canonical_target(self.target_from_row(fn, cfg))

    def target_arch(self, fn) -> str:
        if hasattr(fn, "thumb"):
            return "thumb" if fn.thumb else "arm"
        from .split import _stored_mode

        return "thumb" if _stored_mode(dict(fn)) else "arm"

    def link_function(self, obj: bytes, name: str, target, symbols, read):
        from ...arch import arm

        return arm.link(obj, name, target, symbols, read)

    def export_project(self, net, slug: str, out: Path, log=print) -> dict:
        from .export import export_gba

        return export_gba(net, slug, out, log=log)


GBA = GameBoyAdvance()
