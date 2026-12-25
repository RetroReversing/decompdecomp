"""The GBA reference emulator: mGBA's core (MPL-2.0), run headless to see what the real game does where a port or a
decompiled function behaves differently. It is independent of gba-recomp (consoles/gba/recomp.py), which it checks.

It runs the user's own ROM with scripted input and mGBA's HLE BIOS (never Nintendo's), writes memory and the
picture at chosen frames, and reports which code writes an address (write watchpoints, DMA and BIOS calls included)
or what a function is called with (execution breakpoints, ARM and Thumb). The same ROM and input give the same run:
no save unless given a folder of saves, a clock that counts frames, idle loops really run.

Its source is mGBA's tagged release, pinned in toolchains.toml ([mgba]) and built here (`build`, called by
toolchains.install) with the pinned CMake and the host's C compiler: only the GBA core, as a static library, with
no Qt, SDL, FFmpeg, scripting or debugger, and decompdecomp's own frontend beside this file (frontend.c), which is
built again when it changes.

A dump file is a flat image of EWRAM, IWRAM, the I/O registers, palette, VRAM and OAM, in that order (REGIONS; `read`
takes an address). A picture is the 240x160 screen in the console's own 15-bit colour, little-endian, red in the low
five bits (76,800 bytes). `vis` counts frames (vblanks) since reset, about 59.7 a second.

usage: python -m decompnet.consoles.gba.emulator ROM --vis N [--input SCRIPT] [--dump VI:FILE] [--picture VI:FILE]
       [--watch ADDR[:LEN]] [--break ADDR] [--from VI] [--saves FOLDER] [--hold ADDR:WORD]

With `record=(folder, calls)` the run writes the state each breakpoint's first calls start from (`read_recording`):
registers and memory, which app/behaviour.py and app/call_hints.py replay and read.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from .... import held_values, limits
from ..cartridge_hardware import automatic_values  # noqa: F401 - held_values asks this module for it

HERE = Path(__file__).resolve().parent
TOOL = "mgba"
MAX_BREAKS = 1 << 20  # a bit for each halfword of memory: as many as a game has functions
MAX_TRACE = MAX_BREAKS
BUTTONS = ("A", "B", "SELECT", "START", "RIGHT", "LEFT", "UP", "DOWN", "R", "L")
STICKS = False  # the console has no analogue stick
WIDTH, HEIGHT = 240, 160
# (address, size, offset in a dump)
REGIONS = ((0x02000000, 0x40000, 0), (0x03000000, 0x8000, 0x40000), (0x04000000, 0x400, 0x48000),
           (0x05000000, 0x400, 0x48400), (0x06000000, 0x18000, 0x48800), (0x07000000, 0x400, 0x60800))
DUMP_SIZE = 0x60C00
# what `patches` and the project's hardware values (held_values.py) can hold; a cartridge's registers are read like its ROM
HELD_RANGES = ((0x02000000, 0x02040000, "EWRAM"), (0x03000000, 0x03008000, "IWRAM"), (0x08000000, 0x0E000000, "the cartridge"))
RAM_BYTES = 0x48000  # EWRAM and IWRAM: the part of a dump that is the game's own memory
OWN = ("frontend.c", "addresses.h")
FRONTEND = "mgba-frontend"
# what the build keeps besides the frontend: what it is built again from when its source changes
LIBRARY, DEFINES = "libmgba.a", "defines.txt"
CMAKE_OPTIONS = ("-DCMAKE_BUILD_TYPE=Release", "-DLIBMGBA_ONLY=ON", "-DM_CORE_GBA=ON", "-DM_CORE_GB=OFF",
                 "-DUSE_DEBUGGERS=OFF", "-DCMAKE_POSITION_INDEPENDENT_CODE=ON", "-DCMAKE_POLICY_VERSION_MINIMUM=3.5")
MAX_REPORT = 64 * 1024 * 1024  # bytes of report one run may write


class EmulatorError(RuntimeError):
    pass


def _canonical(address: int) -> int:
    """An address folded onto the first copy of its region, as the hardware mirrors it."""
    region, address = address >> 24, address & 0xFFFFFFFF
    if region == 2:
        return 0x02000000 | (address & 0x3FFFF)
    if region == 3:
        return 0x03000000 | (address & 0x7FFF)
    if region in (5, 7):
        return (region << 24) | (address & 0x3FF)
    if region == 6:
        offset = address & 0x1FFFF
        return 0x06000000 | (offset - 0x8000 if offset >= 0x18000 else offset)
    return address


def offset_of(address: int) -> int | None:
    """Where `address` is in a dump; None for memory a dump doesn't hold (the ROM)."""
    address = _canonical(int(address))
    for start, size, offset in REGIONS:
        if start <= address < start + size:
            return offset + address - start
    return None


def address_of(offset: int) -> int:
    for start, size, at in REGIONS:
        if at <= offset < at + size:
            return start + offset - at
    raise ValueError(f"offset {offset:#x} is past a dump's end")


def read(dump: bytes, address: int, size: int) -> bytes:
    """`size` bytes of a dump at `address` (b"" when the dump doesn't hold them all)."""
    offset = offset_of(address)
    if offset is None or offset_of(address + size - 1) != offset + size - 1 or offset + size > len(dump):
        return b""
    return dump[offset:offset + size]


def png(pictures: list[bytes], cols: int = 1) -> bytes:
    """Pictures (as a run writes them) as one PNG sheet, `cols` across."""
    cols = max(1, min(cols, len(pictures) or 1))
    rows = -(-len(pictures) // cols) or 1
    width, height = cols * WIDTH, rows * HEIGHT
    image = bytearray(width * height * 3)
    for n, picture in enumerate(pictures):
        top, left = (n // cols) * HEIGHT, (n % cols) * WIDTH
        for y in range(HEIGHT):
            values = struct.unpack_from(f"<{WIDTH}H", picture, y * WIDTH * 2)
            line = bytearray()
            for v in values:
                line += bytes(((c << 3) | (c >> 2)) for c in (v & 31, v >> 5 & 31, v >> 10 & 31))
            at = ((top + y) * width + left) * 3
            image[at:at + WIDTH * 3] = line
    scanlines = b"".join(b"\0" + bytes(image[y * width * 3:(y + 1) * width * 3]) for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


# --- the build ----------------------------------------------------------------------------------------------------

def _stamp() -> str:
    import hashlib
    return hashlib.sha256(b"".join((HERE / n).read_bytes() for n in OWN)).hexdigest()


def _run(argv, cwd, what: str, hint: str, timeout: int = 1800) -> None:
    try:
        done = subprocess.run(limits.capped([str(a) for a in argv]), cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise EmulatorError(f"Building the reference emulator ({what}) failed: {error}. It needs {hint}.") from error
    if done.returncode:
        raise EmulatorError(f"Building the reference emulator ({what}) failed. It needs {hint}.\n"
                            + (done.stdout + done.stderr)[-3000:])


def _hint() -> str:
    return ("Xcode Command Line Tools (`xcode-select --install`)" if sys.platform == "darwin" else
            "a C compiler and make (on Debian or Ubuntu: `sudo apt install gcc make`)")


def _programs(dest: Path) -> None:
    """Build the frontend (frontend.c) against an installed core: its headers, library and compile definitions."""
    include = dest / "include"
    defines = (dest / DEFINES).read_text(encoding="utf-8").split()
    libs = ["-framework", "CoreFoundation"] if sys.platform == "darwin" else ["-lpthread"]
    _run(["cc", "-O2", "-std=gnu11", *defines, "-I", include, "-o", dest / FRONTEND, HERE / "frontend.c",
          dest / LIBRARY, "-lm", *libs], dest, "frontend", _hint(), timeout=600)
    (dest / "programs.sha256").write_text(_stamp())


def build(dest: Path, cmake: Path, log=print) -> None:
    """Build the emulator from the pinned source unpacked in dest/source into dest (toolchains.install calls it)."""
    if not shutil.which("make") or not shutil.which("cc"):
        raise EmulatorError(f"The reference emulator is built from its source on this computer, which needs {_hint()}.")
    source = dest / "source"
    with tempfile.TemporaryDirectory(prefix="decomp-mgba-") as tmp:
        out = Path(tmp) / "build"
        log("  building the reference emulator from its pinned source (first install only, a minute or so)")
        _run([cmake, "-S", source, "-B", out, "-G", "Unix Makefiles", *CMAKE_OPTIONS], tmp, "configuring", _hint())
        _run([cmake, "--build", out, "--parallel", str(min(3, os.cpu_count() or 1))], tmp, "compiling", _hint())
        flags = (out / "CMakeFiles" / "mgba.dir" / "flags.make").read_text(encoding="utf-8")
        defines = next((line.partition("=")[2] for line in flags.splitlines() if line.startswith("C_DEFINES")), "")
        (dest / DEFINES).write_text(defines.strip() + "\n", encoding="utf-8")
        shutil.copytree(source / "include", dest / "include", dirs_exist_ok=True)
        shutil.copytree(out / "include", dest / "include", dirs_exist_ok=True)  # (flags.h, what was configured)
        shutil.copyfile(out / LIBRARY, dest / LIBRARY)
        shutil.copyfile(source / "LICENSE", dest / "LICENSE")
    _programs(dest)
    shutil.rmtree(source, ignore_errors=True)  # what runs is kept; the pinned archive stays in .downloads


def current(folder: Path, log=print) -> Path:
    """The installed emulator, its frontend built again if this version's source differs from what built it."""
    stamp = folder / "programs.sha256"
    if stamp.is_file() and stamp.read_text().strip() == _stamp() and (folder / FRONTEND).is_file():
        return folder
    if (folder / LIBRARY).is_file() and (folder / DEFINES).is_file():
        log("building the reference emulator's frontend again (it is missing or its source changed)")
        _programs(folder)
        return folder
    from .... import toolchains
    log("installing the reference emulator again (its files are incomplete)")
    return toolchains.install(TOOL, force=True, log=log)


def installed() -> Path | None:
    """The installed emulator's folder; None when it isn't installed, or when DECOMP_EMULATOR=0 says not to run games."""
    from .... import toolchains

    if os.environ.get("DECOMP_EMULATOR") == "0":
        return None
    return toolchains.path(TOOL) if toolchains.installed(TOOL) else None


_auto = {"lock": threading.Lock(), "failed": 0.0}
RETRY_AFTER = 3600


def ensure(log=print) -> Path | None:
    """`installed()`, after downloading the pinned source and building the emulator when it is missing. None when it
    can't be built here (no build for this computer, DECOMP_AUTO_TOOLS=off, or the build failed: reported to `log`,
    retried after RETRY_AFTER seconds)."""
    from .... import toolchains

    if (found := installed()) is not None:
        return found
    if (os.environ.get("DECOMP_AUTO_TOOLS", "on") == "off" or os.environ.get("DECOMP_EMULATOR") == "0"
            or not toolchains.get(TOOL).supported):
        return None
    with _auto["lock"]:
        if (found := installed()) is not None:
            return found
        if _auto["failed"] and time.monotonic() - _auto["failed"] < RETRY_AFTER:
            return None
        try:
            log("Building the reference emulator (mGBA) from its pinned source; this happens once.")
            toolchains.ensure(TOOL, log=log)
        except Exception as error:
            _auto["failed"] = time.monotonic()
            log(f"The reference emulator could not be built ({str(error)[:200]}).")
            return None
    return installed()


# --- a run --------------------------------------------------------------------------------------------------------

@dataclass
class Hit:
    """A breakpoint hit: `watch` (a write to a watched address, before the store) or `break` (execution reached a
    watched address; `words` are the four words at r0 then). `ra` is lr (a Thumb caller's has bit 0 set), `args` are
    r0-r3, `thumb` the mode of the code at `pc`. A watch's `via` is "cpu", "dma" (`pc` is the last instruction run)
    or "bios" (`pc` is the SWI that called the BIOS routine which wrote)."""
    kind: str
    vi: int
    pc: int
    ra: int
    args: tuple[int, int, int, int]
    v0: int
    words: tuple[int, ...] = ()
    thumb: bool = True
    via: str = "cpu"
    address: int = 0
    value: int = 0
    width: int = 0  # a watch: the bytes stored


@dataclass
class Copy:
    """A copy out of the ROM one DMA channel or BIOS call made: `bytes` from `source` to `destination` at frame `vi`."""
    vi: int
    source: int
    destination: int
    bytes: int


@dataclass
class Use:
    """A word of the ROM the run used as an address (`addresses=True`, addresses.h): at `origin` the number `value`
    was loaded, and at frame `vi` the code at `pc` used `address`, that number or one near it, to read, write or
    (`code`) run what is there."""
    vi: int
    origin: int
    value: int
    address: int
    pc: int
    code: bool


@dataclass
class Run:
    vis: int = 0
    hits: list[Hit] = field(default_factory=list)
    dumps: dict[int, Path] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    timed_out: bool = False
    pictures: dict[int, Path] = field(default_factory=dict)
    recorded: list[Path] = field(default_factory=list)  # EMU_RECORD: each call's <path>.state and <path>.mem
    used: list[Use] = field(default_factory=list)  # `addresses=True`: each word of the ROM once, first use first
    copies: list[Copy] = field(default_factory=list)  # `addresses=True`: what was copied out of the ROM in one go


@dataclass
class Recording:
    """One recorded call: the registers at the function's entry (r0-r14, `pc`, CPSR) and, on demand, the memory
    there and the ROM (little-endian; read where asked, never held). `code` is the function's bytes, set by whoever
    reads the code with it (app/call_hints.py)."""
    base: Path
    pc: int
    gpr: list[int]
    cpsr: int
    frame: int
    rom: Path
    code: bytes = b""

    @property
    def thumb(self) -> bool:
        return bool(self.cpsr & 0x20)

    def read(self, address: int, width: int = 4) -> int | None:
        """The `width` bytes (1, 2, 4 or 8) at an address before the call, or None outside memory and the ROM."""
        try:
            if 8 <= address >> 24 <= 13:
                path, offset = self.rom, address & 0x01FFFFFF
            else:
                for base, size, at in REGIONS:
                    if base <= address and address + width <= base + size:
                        path, offset = Path(f"{self.base}.mem"), at + address - base
                        break
                else:
                    return None
            with open(path, "rb") as handle:
                handle.seek(offset)
                data = handle.read(width)
        except OSError:
            return None
        return int.from_bytes(data, "little") if len(data) == width else None


def read_recording(base: Path) -> Recording:
    """The registers of a recorded call (frontend.c's `record`)."""
    head, _, rom = Path(f"{base}.state").read_text().partition("\n")
    words = head.split()
    return Recording(Path(base), int(words[0], 16), [int(w, 16) for w in words[1:16]], int(words[16], 16),
                     int(words[17]), Path(rom.strip()))


def parse(report: str) -> Run:
    """The frontend's report (frontend.c's header lists its lines)."""
    out = Run()
    for line in report.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] in ("watch", "break") and len(parts) == 18:
            try:
                pc, ra, r0, r1, r2, r3, v0 = (int(p, 16) for p in parts[2:9])
                address, value = int(parts[11], 16), int(parts[12], 16)
                words = tuple(int(p, 16) for p in parts[13:17])
                out.hits.append(Hit(parts[0], int(parts[1]), pc, ra, (r0, r1, r2, r3), v0, words, parts[9] == "1",
                                    ("cpu", "dma", "bios")[int(parts[10])], address, value, int(parts[17])))
            except (ValueError, IndexError):
                continue  # (a line cut short when a run was killed)
        elif parts[0] in ("dumped", "pictured") and len(parts) >= 3:
            (out.dumps if parts[0] == "dumped" else out.pictures)[int(parts[1])] = Path(line.split(None, 2)[2])
        elif parts[0] == "address" and len(parts) == 7:
            try:
                out.used.append(Use(int(parts[1]), *(int(p, 16) for p in parts[2:6]), parts[6] == "1"))
            except ValueError:
                continue
        elif parts[0] == "copy" and len(parts) == 5:
            try:
                out.copies.append(Copy(int(parts[1]), *(int(p, 16) for p in parts[2:5])))
            except ValueError:
                continue
        elif parts[0] == "recorded" and len(parts) >= 4:
            out.recorded.append(Path(line.split(None, 3)[3]))
        elif parts[0] in ("stopped", "frame") and len(parts) == 2 and parts[1].isdigit():
            out.vis = max(out.vis, int(parts[1]))
        elif parts[0] == "error":
            out.errors.append(line)
    return out


def run(rom: Path, vis: int, *, inputs: str = "", dumps: dict[int, Path] | None = None,
        watches: list[tuple[int, int]] | tuple = (), breaks: list[int] | tuple = (), report_from: int = 0,
        max_hits: int = 200, expansion_pak: bool = False, controller_pak: bool = False, timeout: float = 1800,
        record=None, stop=lambda: False, on_record=None, pending: int = 0, on_call=None, on_call_progress=None,
        frame_dumps=None, vi_frame_dumps=None, input_clock: str = "vi", extra_env: dict[str, str] | None = None,
        saves: Path | None = None, patches: dict[int, int] | None = None, first_only: bool = False,
        writes: tuple = (), scenes: tuple[int, ...] | list[int] = (), audio_log: Path | None = None,
        pictures: dict[int, Path] | None = None, addresses: bool = False) -> Run:
    """Run the user's ROM in the reference emulator for `vis` frames. `inputs`: "vi:BUTTON+BUTTON,vi:..." (BUTTONS);
    `dumps` and `pictures`: {vi: file}; `watches`: (address, length) write watchpoints; `breaks`: addresses to stop
    at. `saves`: a folder the game's save is read from and written to (<rom name>.sav); without one the run starts
    with a blank save and leaves none. `patches`: {address: word} held from the first frame, with the
    project's hardware values (held_values.py), which every run has; `writes`: [(vi, address,
    size, value)] written once. `first_only`: each break is reported once and then switched off; `scenes`: frames at
    which every break is switched on again. `audio_log`: the sound, a record a frame, as port/sound_compare.read_log reads it (16-bit
    stereo at 65,536 Hz). `timeout` and `stop` end the run early, keeping what it reported. `addresses`: report which
    words of the ROM the run used as addresses (Run.used); several times slower.

    `record=(folder, calls)`: the state at each of the first `calls` calls of each break, as `read_recording` reads it
    (Run.recorded); the run ends once all are taken. `on_record(path)` is told of each as it comes, and `pending`
    makes the emulation wait while that many are untaken.

    The N64's `expansion_pak` and `controller_pak` are ignored. Its other N64-only arguments (call streaming, graphics task dumps,
    the "frames" input clock) are refused."""
    refused = [name for name, value in (("on_call", on_call), ("on_call_progress", on_call_progress),
                                        ("frame_dumps", frame_dumps), ("vi_frame_dumps", vi_frame_dumps)) if value]
    if input_clock != "vi":
        refused.append(f"input_clock={input_clock!r}")
    if refused:
        raise EmulatorError(f"The Game Boy Advance's reference emulator can't do this yet: {', '.join(refused)}.")
    # whoever asked for a run wants it: build it now rather than refuse. Its progress goes to stderr: a tool worker's
    # stdout carries its replies (app/tool_workers.py)
    folder = installed() or ensure(lambda line: print(line, file=sys.stderr))
    if folder is None:
        raise EmulatorError("The reference emulator isn't installed: install mGBA under Compilers & tools → Tools "
                            "(it builds from its source).")
    if not 1 <= vis <= 1 << 30:
        raise EmulatorError("vis is at least 1 frame")
    if len(watches) > 64:
        raise EmulatorError("At most 64 write watches in one run")
    env = {k: v for k, v in os.environ.items() if not k.startswith("EMU_")}
    env.update(extra_env or {})
    env.update(EMU_VIS=str(int(vis)), EMU_MAX=str(int(max_hits)), EMU_FROM=str(int(report_from)))
    if inputs:
        env["EMU_INPUT"] = "".join(inputs.split()).upper()
    for key, wanted in (("EMU_DUMP", dumps), ("EMU_PICTURE", pictures)):
        if wanted:
            env[key] = "\n".join(f"{int(vi)}:{Path(p).resolve()}" for vi, p in sorted(wanted.items()))
    if audio_log is not None:
        env["EMU_AUDIO"] = str(Path(audio_log).resolve())
    if watches:
        env["EMU_WATCH"] = ",".join(f"{a & 0xFFFFFFFF:X}:{n:X}" for a, n in watches)
    patches = {**held_values.for_run(rom, sys.modules[__name__]), **(patches or {})}
    if patches:
        env["EMU_PATCH"] = ",".join(f"{a & 0xFFFFFFFF:X}:{w & 0xFFFFFFFF:X}" for a, w in sorted(patches.items()))
    if writes:
        env["EMU_WRITES"] = ",".join(f"{int(vi)}:{a & 0xFFFFFFFF:X}:{int(n)}:{v & 0xFFFFFFFF:X}"
                                     for vi, a, n, v in writes)
    if addresses:
        env["EMU_ADDRESSES"] = "1"
    if first_only:
        env["EMU_FIRST"] = "1"
        if scenes:
            env["EMU_SCENES"] = ",".join(str(int(v)) for v in scenes)
    if record is not None:
        env["EMU_RECORD"] = f"{Path(record[0]).resolve()}:{int(record[1])}"
        Path(record[0]).mkdir(parents=True, exist_ok=True)
        if pending:
            env["EMU_RECORD_PENDING"] = str(int(pending))
    folder = current(folder)
    rom = Path(rom).resolve()
    with tempfile.TemporaryDirectory(prefix="decomp-gba-emulator-") as tmp:
        if breaks:
            listing = Path(tmp) / "breaks.txt"  # (a game's functions are more than one environment string holds)
            listing.write_text(",".join(f"{a & 0xFFFFFFFF:X}" for a in breaks))
            env["EMU_BREAK_FILE"] = str(listing)
        if saves is not None:
            Path(saves).mkdir(parents=True, exist_ok=True)
            env["EMU_SAVE"] = str(Path(saves).resolve() / (rom.stem + ".sav"))
        report, errors = Path(tmp) / "report.txt", Path(tmp) / "errors.txt"
        with open(report, "wb") as out, open(errors, "wb") as err:
            proc = subprocess.Popen(limits.capped([str(folder / FRONTEND), str(rom)]), cwd=tmp, env=env,
                                    stdout=out, stderr=err)
            started, cut = time.monotonic(), False
            told, partial = 0, b""

            def tell():  # each recording as it comes, while the emulation goes on (or waits for it to be taken)
                nonlocal told, partial
                if on_record is None:
                    return
                with open(report, "rb") as handle:
                    handle.seek(told)
                    data = handle.read()
                told += len(data)
                *lines, partial = (partial + data).split(b"\n")
                for line in lines:
                    if line.startswith(b"recorded "):
                        on_record(Path(line.decode("utf-8", "replace").split(None, 3)[3]))
            try:
                while True:
                    try:
                        proc.wait(0.05)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    tell()
                    if stop() or time.monotonic() - started > timeout or report.stat().st_size > MAX_REPORT:
                        cut = True
                        break
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            tell()
        if cut and stop():
            raise EmulatorError("Stopped.")
        with open(report, "rb") as handle:
            result = parse(handle.read(MAX_REPORT).decode("utf-8", "replace"))
        result.timed_out = cut
        if not cut and proc.returncode:
            detail = "; ".join(result.errors[:3]) or errors.read_text(errors="replace")[-400:].strip()
            raise EmulatorError(f"The emulator stopped with {'signal ' + str(-proc.returncode) if proc.returncode < 0 else 'status ' + str(proc.returncode)}"
                                + (f": {detail}" if detail else "."))
    return result


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m decompnet.consoles.gba.emulator")
    p.add_argument("rom", type=Path)
    p.add_argument("--vis", type=int, default=600)
    p.add_argument("--input", default="")
    p.add_argument("--dump", action="append", default=[], metavar="VI:FILE")
    p.add_argument("--picture", action="append", default=[], metavar="VI:FILE")
    p.add_argument("--watch", action="append", default=[], metavar="ADDR[:LEN]")
    p.add_argument("--break", action="append", default=[], metavar="ADDR", dest="breaks")
    p.add_argument("--from", type=int, default=0, dest="report_from")
    p.add_argument("--saves", type=Path)
    p.add_argument("--hold", action="append", default=[], metavar="ADDR:WORD", help="a word held in memory, in hex")
    args = p.parse_args(argv)

    def files(items):
        return {int(vi): Path(path) for vi, _, path in (i.partition(":") for i in items)}

    watches = [(int(a, 16), int(n or "4", 16)) for a, _, n in (w.partition(":") for w in args.watch)]
    try:
        result = run(args.rom, args.vis, inputs=args.input, dumps=files(args.dump), pictures=files(args.picture),
                     watches=watches, breaks=[int(a, 16) for a in args.breaks], report_from=args.report_from,
                     saves=args.saves, patches={int(a, 16): int(w, 16) for a, _, w in (h.partition(":") for h in args.hold)})
    except EmulatorError as error:
        print(error, file=sys.stderr)
        return 1
    for h in result.hits:
        print(f"{h.kind} vi={h.vi} pc={h.pc:08X} lr={h.ra:08X} r0-r3=" + " ".join(f"{a:08X}" for a in h.args)
              + (f" via={h.via} value={h.value:X}" if h.kind == "watch" else ""))
    for vi, path in sorted({**result.dumps, **result.pictures}.items()):
        print(f"wrote frame {vi}: {path}")
    print(f"stopped at frame {result.vis}" + (" (cut short)" if result.timed_out else ""))
    for error in result.errors:
        print(error)
    return 0
