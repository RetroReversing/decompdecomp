"""Check pictures, state and sound for the GBA (app/picture_check.py, state_check.py, sound_check.py): the
`Console.accuracy` part (docs/PORTING.md, "GBA: checking your C").

The side under test is the project's matched C in the windowless player (matched/headless.py, the machine Play uses).
The console is the reference emulator, mGBA (emulator/). A third run, the ROM alone on the player's machine, is the
control: mGBA models the hardware itself and starts a frame earlier, and the C takes other cycles than the code it
replaces, so the same moment can differ for reasons that aren't the C's. So a moment is the C's to answer for only when
it matches neither mGBA's nor the ROM alone's, at any frame within WINDOW of it (sound: a quarter second unlike
the ROM alone's, after mGBA's loudness is brought to the player's). The first such difference is traced to
a function: matched functions are switched back to the ROM's code, by bisection, until it goes away.
"""

from __future__ import annotations

import shutil
import struct
import threading
from array import array
from pathlib import Path

from ...network import NetworkError
from . import emulator
from .matched import headless

OURS = "your C"
WINDOW = 3  # frames either side a moment may match at: the C's own cycles move things by a frame or so
FRAME_RATE = 16777216 / 280896  # 59.73 frames a second
PICTURES = 30  # moments compared
STATES = 20
ABOUT = {
    "ours": "Your C", "reference": "mGBA",
    "frames": "A frame is one screen, about 60 a second.",
    "pictures": "not checked yet: Check pictures runs your matched C, the ROM alone and mGBA with the same buttons and "
                "compares the screens",
    "state": "not checked yet: Check state reads the structs you name from your C's memory, the ROM's and mGBA's at the "
             "same frames and names the first that differs",
    "sound": "not checked yet: Check sound compares what your C, the ROM alone and mGBA play, quarter second by quarter "
             "second",
    "titles": {
        "pictures": "Run your matched C, the ROM alone and mGBA with the same buttons and compare the screens. A difference "
                    "is named only where your C matches neither. Local CPU, no AI tokens.",
        "state": "Run your matched C, the ROM alone and mGBA with the same buttons, read the structs you name from memory "
                 "at chosen frames and name the first frame, object and field where your C differs from both. Local CPU, "
                 "no AI tokens.",
        "sound": "Run your matched C, the ROM alone and mGBA with the same buttons and name the first moment where your C "
                 "sounds unlike both. Local CPU, no AI tokens.",
    },
}


def missing(console) -> str | None:
    """Why the checks can't run on this computer, or None."""
    if console.emulator.installed() is None:
        return "The Game Boy Advance reference emulator isn't installed: install mGBA under Compilers & tools → Tools."
    return None


def moments(frames: int, count: int) -> list[int]:
    """`count` frames spread from the first second to the end of the run."""
    frames = max(int(frames), 2 * WINDOW + 2)
    last = frames - WINDOW - 1
    first = min(60, last)
    return sorted({first + i * (last - first) // max(count - 1, 1) for i in range(count)})


def around(n: int) -> range:
    return range(max(n - WINDOW, 1), n + WINDOW + 1)


def later(inputs: str) -> str:
    """The script for mGBA, whose frame n + 1 is the player's frame n: every press a frame later."""
    entries = "".join(inputs.split()).split(",")
    return ",".join(f"{int(f) + 1}:{keys}" for f, _, keys in (e.partition(":") for e in entries if e) if f.isdigit())


def bisect(functions: list[dict], persists) -> dict | None:
    """The function whose switch removes a difference: `persists(addresses)` says whether it is still there with those
    run as the ROM's own code. None when there is no difference left to chase or switching them all off keeps it."""
    addresses = [f["vram"] for f in functions]
    if not functions or persists(addresses):
        return None
    low, high = 0, len(addresses)  # persists with the first `low` switched off, not with the first `high`
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if persists(addresses[:middle]) else (low, middle)
    return {"function": functions[high - 1]["name"], "alone": not persists([addresses[high - 1]])}


class Runs:
    """One check's three sides: the matched C built as it is now, the ROM alone and mGBA."""

    def __init__(self, net, slug: str, proj, console, work: Path, inputs: str, log, stop: threading.Event, report):
        from ...app import matched_play
        from ...app.recompile import build_turn

        self.console, self.work, self.inputs, self.log, self.stop, self.report = console, work, inputs.strip(), log, stop, report
        try:
            headless.keys(self.inputs)  # a mistake in the script is said before a minute of building
            headless.program(log)
        except headless.HeadlessError as error:
            raise NetworkError(str(error)) from None
        root = Path(proj["root"])
        folder = console.matched_build.folder(root)
        work.mkdir(parents=True, exist_ok=True)
        with build_turn(folder, log, stop.is_set, resource="matched build", slug=slug):
            summary = matched_play.build(net, slug, log, stop.is_set)
            built = console.matched_build.library(folder)
            self.library = work / built.name  # (our own copy: a Play may rebuild while we run)
            shutil.copy2(built, self.library)
        self.rom = root / net.cfg(proj)["rom"]["file"]
        switched = matched_play.original(root)
        self.switched = [f["vram"] for f in summary["built"] if f["name"] in switched]
        self.built = [f for f in summary["built"] if f["name"] not in switched]
        self.reached: list[dict] = []

    def step(self, phase: str) -> None:
        if self.stop.is_set():
            raise NetworkError("Stopped: nothing was kept for this run.")
        self.log(phase)
        self.report({"phase": phase})

    def c(self, frames: int, original=(), **wanted):
        try:
            run = headless.run(self.rom, frames, library=self.library, inputs=self.inputs,
                               original=[*self.switched, *original], log=self.log, **wanted)
        except headless.HeadlessError as error:
            raise NetworkError(str(error)) from None
        if not original:
            self.reached = [f for f in self.built if run.counts.get(f["vram"])]
            if not self.reached:
                raise NetworkError("The run never reached a function that runs from your C, so there is nothing of yours to "
                                   "check: run longer, give a controller script, or match more functions.")
        return run

    def rom_alone(self, frames: int, **wanted):
        try:
            return headless.run(self.rom, frames, inputs=self.inputs, log=self.log, **wanted)
        except headless.HeadlessError as error:
            raise NetworkError(str(error)) from None

    def reference(self, frames: int, **wanted):
        """mGBA run to the player's frame `frames`; `wanted` files are by mGBA's own frame numbers, one later."""
        try:
            run = self.console.emulator.run(self.rom, frames + 1, inputs=later(self.inputs), stop=self.stop.is_set, **wanted)
        except emulator.EmulatorError as error:
            raise NetworkError(str(error)) from None
        if run.timed_out:
            raise NetworkError("mGBA didn't finish the run in time.")
        return run

    def locate(self, persists) -> dict | None:
        self.step("Finding the function: switching matched functions back to the ROM's code")
        return bisect(self.reached, persists)


def _files(folder: Path, prefix: str, frames, later_by: int = 0) -> dict[int, Path]:
    return {n + later_by: folder / f"{prefix}{n:06d}" for n in sorted(frames)}


def _read(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


# --- pictures ---------------------------------------------------------------------------------------------------------

def _rgb(raw: bytes) -> list[tuple[int, int, int]]:
    return [tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10)) for v in array("H", raw)]


def _closest(ours: bytes, candidates: list[bytes], tolerance: int) -> tuple[float, float | None, bytes]:
    """(% of pixels that differ, % with no equal pixel within the tolerance, the picture) of the candidate nearest ours."""
    from ...port import frame_compare as images

    if ours in candidates:
        return 0.0, None, ours
    mine = array("H", ours)
    ranked = sorted(dict.fromkeys(candidates), key=lambda c: sum(a != b for a, b in zip(mine, array("H", c))))[:2]
    best = None
    a = _rgb(ours)
    for other in ranked:
        b = _rgb(other)
        differ = 100.0 * sum(p != q for p, q in zip(a, b)) / len(a)
        near = images.unmatched(b, a, emulator.WIDTH, emulator.HEIGHT, tolerance) if tolerance and differ else None
        if best is None or (differ if near is None else near) < (best[0] if best[1] is None else best[1]):
            best = (differ, near, other)
    return best


def _matches(differ: float, near: float | None) -> bool:
    return (differ if near is None else near) == 0


def pictures(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, tolerance: int, log,
             stop: threading.Event, report, **_) -> list[dict]:
    from ...port import frame_compare as images

    work = out / "work"
    try:
        runs = Runs(net, slug, proj, console, work, inputs, log, stop, report)
        chosen = moments(tasks, PICTURES)
        wanted = {m for n in chosen for m in around(n)}
        runs.step("Running your C")
        runs.c(max(chosen), pictures=_files(work, "c", chosen))
        runs.step("Running the ROM alone")
        runs.rom_alone(max(wanted), pictures=_files(work, "a", wanted))
        runs.step("Running the game in mGBA")
        runs.reference(max(wanted), pictures=_files(work, "r", wanted, 1))
        runs.step("Comparing the pictures")
        results: list[dict] = []
        others: dict[int, tuple[list[bytes], list[bytes]]] = {}
        for n in chosen:
            ours = _read(work / f"c{n:06d}")
            alone = [p for m in around(n) if (p := _read(work / f"a{m:06d}"))]
            console_frames = [p for m in around(n) if (p := _read(work / f"r{m:06d}"))]
            if ours is None or not alone or not console_frames:
                results.append({"task": n, "missing": "port" if ours is None else "baseline"})
                continue
            others[n] = alone, console_frames
            differ, near, theirs = _closest(ours, console_frames, tolerance)
            entry = {"task": n, "image": 0}
            same_machine = _read(work / f"a{n:06d}")
            # the two machines on their own, ignoring the C
            if same_machine is not None and not _matches(*_closest(same_machine, console_frames, tolerance)[:2]):
                entry["machine"] = True
            if not _matches(differ, near):
                beside_rom = _closest(ours, alone, tolerance)
                if _matches(*beside_rom[:2]):
                    differ, near = 0.0, None  # it is what the ROM's own code draws here
                elif (beside_rom[0] if beside_rom[1] is None else beside_rom[1]) < (differ if near is None else near):
                    differ, near = beside_rom[:2]
            entry.update(differ_pct=round(differ, 3), near_pct=None if near is None else round(near, 3))
            entry["file"] = f"frame{n:06d}.png"
            a, b = _rgb(theirs), _rgb(ours)
            images.side_by_side(out / entry["file"], [(emulator.WIDTH, emulator.HEIGHT, a), (emulator.WIDTH, emulator.HEIGHT, b),
                                                       (emulator.WIDTH, emulator.HEIGHT, images.difference(a, b))])
            results.append(entry)
        wrong = next((r for r in results if "differ_pct" in r and not _matches(r["differ_pct"], r["near_pct"])), None)
        if wrong is not None:
            n = wrong["task"]
            candidates = [p for side in others[n] for p in side]

            def persists(original) -> bool:
                path = work / f"b{n:06d}"
                runs.step(f"Looking for the function: frame {n} with {len(original)} switched off")
                path.unlink(missing_ok=True)
                runs.c(n, original=original, pictures={n: path})
                return not _matches(*_closest(path.read_bytes(), candidates, tolerance)[:2])

            if found := runs.locate(persists):
                wrong["located"] = found
        return results
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --- state -------------------------------------------------------------------------------------------------------------

def capture(dump: bytes, regions) -> dict[str, int]:
    """port/state_log.capture for a little-endian dump of the GBA's memories: a field outside them is left out."""
    from ...port import state_log

    out: dict[str, int] = {}
    for r in regions:
        for i in range(r.count):
            for f in r.fields:
                if raw := emulator.read(dump, r.address + i * r.size + f.offset, f.size):
                    out[state_log.key(r, i, f)] = int.from_bytes(raw, "little")
    return out


def state(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, regions, log, stop: threading.Event,
          report, dev_boot: bool = False) -> dict:
    """{console, port: {frame: values}, moments, locate, machine}. A field where your C holds what mGBA or the ROM alone
    holds at some frame nearby is shown as agreeing: its console value is your C's."""
    if not any(emulator.offset_of(r.address) is not None for r in regions):
        raise NetworkError("None of those regions is in the game's memory (EWRAM 02000000, IWRAM 03000000, the video "
                           "memories): name variables the game writes, not data in the ROM.")
    work = out / "work"  # (app/state_check.py removes it, once any function has been looked for)
    runs = Runs(net, slug, proj, console, work, inputs, log, stop, report)
    chosen = moments(tasks, STATES)
    wanted = {m for n in chosen for m in around(n)}
    runs.step("Running your C")
    runs.c(max(chosen), dumps=_files(work, "c", chosen))
    runs.step("Running the ROM alone")
    runs.rom_alone(max(wanted), dumps=_files(work, "a", wanted))
    runs.step("Running the game in mGBA")
    runs.reference(max(wanted), dumps=_files(work, "r", wanted, 1))
    runs.step("Comparing the state")

    def values(path: Path) -> dict[str, int] | None:
        raw = _read(path)
        return None if raw is None else capture(raw, regions)

    theirs: dict[int, dict] = {}
    ours: dict[int, dict] = {}
    allowed: dict[int, dict[str, set]] = {}
    machine = 0
    for n in chosen:
        mine = values(work / f"c{n:06d}")
        alone = [v for m in around(n) if (v := values(work / f"a{m:06d}")) is not None]
        references = {m: v for m in around(n) if (v := values(work / f"r{m:06d}")) is not None}
        if mine is None or not alone or n not in references:
            continue
        ours[n] = mine
        theirs[n] = dict(references[n])
        allowed[n] = {k: {v.get(k) for v in (*alone, *references.values())} for k in mine}
        for k, value in mine.items():
            if value in allowed[n][k]:
                theirs[n][k] = value
        here = values(work / f"a{n:06d}") or {}
        machine += sum(1 for k, v in references[n].items() if all(a.get(k) != v for a in alone) and k in here)

    def locate(first: dict) -> dict | None:
        n, key = first["frame"], first["key"]

        def persists(original) -> bool:
            path = work / f"b{n:06d}"
            runs.step(f"Looking for the function: frame {n} with {len(original)} switched off")
            path.unlink(missing_ok=True)
            runs.c(n, original=original, dumps={n: path})
            return values(path).get(key) not in allowed[n][key]

        return runs.locate(persists)

    return {"console": theirs, "port": ours, "moments": len(chosen), "locate": locate, "machine": machine}


# --- sound -------------------------------------------------------------------------------------------------------------

def _track(path: Path):
    """The player's sound: 16-bit stereo from the first frame on."""
    from ...port import sound_compare as sc

    pcm = array("h")
    raw = path.read_bytes() if path.is_file() else b""
    pcm.frombytes(raw[:len(raw) - len(raw) % 4])
    if struct.pack("=H", 1) != struct.pack("<H", 1):
        pcm.byteswap()
    return sc.Track(headless.SOUND_RATE, pcm, {headless.SOUND_RATE: len(pcm) // 2})


def _unlike(mine, other, at: float) -> bool:
    """Whether the quarter second of `mine` at `at` is another sound than `other`'s at every frame within WINDOW."""
    from ...port import sound_compare as sc

    end = at + sc.WINDOW
    ours = sc.measure(mine, at, end)
    for shift in sorted(range(-WINDOW, WINDOW + 1), key=abs):
        a = max(at + shift / FRAME_RATE, 0.0)
        theirs = sc.measure(other, a, a + sc.WINDOW)
        if not ours["sound"] and not theirs["sound"] or sc.classify(theirs, ours) is None:
            return False
    return True


def level(reference, alone):
    """mGBA's track brought to the player's loudness: the two machines mix to different scales (mGBA some 10 dB louder).
    The gain is the median between mGBA and the ROM alone, window by window, so the C's own level never sets it."""
    from ...port import sound_compare as sc

    gaps = []
    for w in range(int(min(reference.seconds, alone.seconds) / sc.WINDOW)):
        x, y = (sc.measure(t, w * sc.WINDOW, (w + 1) * sc.WINDOW, bands=False) for t in (reference, alone))
        if x["sound"] and y["sound"]:
            gaps.append(x["db"] - y["db"])
    if not gaps:
        return reference
    gain = 10 ** (-sorted(gaps)[len(gaps) // 2] / 20)
    return sc.Track(reference.rate, array("h", [max(min(int(v * gain), 32767), -32768) for v in reference.pcm]), reference.rates)


def judge(reference, alone, mine, align: bool = True) -> dict:
    """port/sound_compare.compare of mGBA's and your C's, keeping only what the ROM alone doesn't do too: a window that
    is also unlike the ROM's own sound, or a start or rate that differs from it. {result, mine (lined up with mGBA's)}."""
    from ...port import sound_compare as sc

    result = sc.compare(reference, mine, align=align)
    applied = result["onset"]["offset"] if result["onset"]["applied"] else 0.0
    control = sc.compare(alone, mine, align=False)
    own_start = any(d["kind"] in ("late", "early") for d in control["list"])
    own_rate = any(d["kind"] == "rate" for d in control["list"])
    lined = sc.shifted(mine, -applied) if applied else mine
    kept = []
    for d in result["list"]:
        if "window" not in d:
            if own_start and d["kind"] in ("late", "early") or own_rate and d["kind"] == "rate":
                kept.append(d)
        elif _unlike(mine, alone, max(d["at"] + applied, 0.0)):
            kept.append(d)
    by_kind: dict[str, dict] = {}
    for d in kept:
        k = by_kind.setdefault(d["kind"], {"count": 0, "first_at": d["at"]})
        k["count"] += 1
    windows = sum(1 for d in kept if "window" in d)
    result.update(list=kept, by_kind=by_kind, differences=len(kept), differing_windows=windows,
                  same=result["sounding"] - windows, first=kept[0] if kept else None,
                  machine=sum(1 for d in sc.compare(reference, alone, align=align)["list"] if "window" in d))
    return {"result": result, "mine": lined, "offset": applied}


def sound(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, align: bool, log, stop: threading.Event,
          report, dev_boot: bool = False) -> dict:
    """{tracks: [mGBA's, your C's], result, vi_hz, locate}."""
    from ...port import sound_compare as sc

    work = out / "work"  # (app/sound_check.py removes it, once any function has been looked for)
    runs = Runs(net, slug, proj, console, work, inputs, log, stop, report)
    frames = max(int(tasks), 60)
    runs.step("Running your C")
    runs.c(frames, audio=work / "c.raw")
    runs.step("Running the ROM alone")
    runs.rom_alone(frames, audio=work / "a.raw")
    runs.step("Running the game in mGBA")
    runs.reference(frames, audio_log=work / "r.snd")
    runs.step("Comparing the sound")
    mine, alone = _track(work / "c.raw"), _track(work / "a.raw")
    heard = sc.read_log(work / "r.snd")
    if not heard or sc.onset(sc.timeline(heard, FRAME_RATE)) is None:
        raise NetworkError("The game played no sound in mGBA in this run: run longer, or give a controller script that "
                           "gets the game as far as its sound.")
    # mGBA's frame n + 1 is the player's frame n
    reference = level(sc.shifted(sc.timeline(heard, FRAME_RATE), -1 / FRAME_RATE), alone)
    judged = judge(reference, alone, mine, align)

    def locate(first: dict) -> dict | None:
        if "window" not in first:
            return None
        at = max(first["at"] + judged["offset"], 0.0)
        upto = min(int((at + sc.WINDOW) * FRAME_RATE) + WINDOW + 2, frames)

        def persists(original) -> bool:
            runs.step(f"Looking for the function: {at:.2f} s with {len(original)} switched off")
            runs.c(upto, original=original, audio=work / "b.raw")
            return _unlike(_track(work / "b.raw"), alone, at)

        return runs.locate(persists)

    return {"tracks": [reference, judged["mine"]], "result": judged["result"], "vi_hz": FRAME_RATE, "locate": locate}
