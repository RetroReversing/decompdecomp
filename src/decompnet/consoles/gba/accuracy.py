"""Check pictures, state and sound for the GBA (app/picture_check.py, state_check.py, sound_check.py): the
`Console.accuracy` part (docs/PORTING.md, "GBA: checking your C").

The side under test is the project's matched C in the windowless player (matched/headless.py, the machine Play uses).
The console is the reference emulator, mGBA (emulator/). A third run, the ROM alone on the player's machine, is the
control: mGBA models the hardware itself and starts a frame earlier, and the C takes other cycles than the code it
replaces, so the same moment can differ for reasons that aren't the C's. So a moment is the C's to answer for only when
it matches neither mGBA's nor the ROM alone's, at any frame within WINDOW of it (sound: a quarter second unlike
both, after mGBA's loudness is brought to the player's). And where mGBA and the ROM alone disagree with each other, that
picture, field or quarter second depends on the machine or its timing, so it is no evidence against the C: it is counted
as one the check can't judge. So is whatever is left that doesn't survive a change of timing: both sides are run again
with a few idle cycles in every frame (STALLS), and a difference must stay through each of them, with the ROM alone
producing what your C holds in none. (On a real game one function's few dozen cycles at boot changed a structure 860
frames later.)

A game may also copy locals it never filled into its own variables. What they hold is what earlier calls left on the
stack, and C built for your computer leaves other leftovers there, so matched C differs from the ROM in them. Check state
proves this instead of guessing: the ROM alone is run twice more with the locals each of its functions makes room for
filled with two patterns (FILLS). Nothing else changes, so a variable that differs between those runs is one the game
sets from memory it never filled. It isn't judged, and the result names it (`rom_alone` with `fill`). The first difference left is traced to a function: matched functions are switched back to
the ROM's code, by bisection, until it goes away.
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
from .shiftability import picture as _rgb

OURS, REFERENCE = "your C", "mGBA"  # what results call the two sides
WINDOW = 3  # frames either side a moment may match at: the C's own cycles move things by a frame or so
FRAME_RATE = 16777216 / 280896  # 59.73 frames a second
STALLS = (8, 64, 512)  # idle cycles a frame: the runs that show what depends on exact timing
FILLS = (0x55, 0xAA)  # written over new locals in two runs of the ROM alone; between them every bit differs
PICTURES = 30  # moments compared
STATES = 20
ABOUT = {
    "ours": "Your C", "reference": "mGBA",
    "frames": "A frame is one screen, about 60 a second.",
    "pictures": "not checked yet: Check pictures runs your matched C, the ROM alone and mGBA with the same buttons and "
                "compares the screens",
    "state": "not checked yet: Check state reads the game's variables from your C's memory, the ROM's and mGBA's at the "
             "same frames and names the first that differs",
    "sound": "not checked yet: Check sound compares what your C, the ROM alone and mGBA play, quarter second by quarter "
             "second",
    "titles": {
        "pictures": "Run your matched C, the ROM alone and mGBA with the same buttons and compare the screens. A difference "
                    "is named only where your C matches neither. Local CPU, no AI tokens.",
        "state": "Run your matched C, the ROM alone and mGBA with the same buttons, read the variables you name (or the "
                 "most used ones) from memory at chosen frames and name the first frame, object and field where your C differs from both. Local CPU, "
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


def _moved(inputs: str, frames: int) -> str:
    entries = "".join(inputs.split()).split(",")
    return ",".join(f"{max(int(f) + frames, 0)}:{keys}" for f, _, keys in (e.partition(":") for e in entries if e) if f.isdigit())


def later(inputs: str) -> str:
    """The script for mGBA, whose frame n + 1 is the player's frame n: every press a frame later."""
    return _moved(inputs, 1)


def earlier(inputs: str) -> str:
    """A playthrough's script, timed in mGBA's frames, for the checks here, timed in the player's."""
    return _moved(inputs, -1)


def bisect(functions: list[dict], persists) -> dict | None:
    """The function whose switch removes a difference: `persists(addresses)` says whether it is still there with those
    run as the ROM's own code. Call it for a difference that is there with none switched. None when there is nothing to
    switch or switching them all off keeps it."""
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

    def c(self, frames: int, original=(), stall: int = 0, **wanted):
        try:
            run = headless.run(self.rom, frames, library=self.library, inputs=self.inputs,
                               original=[*self.switched, *original], stall=stall, log=self.log, **wanted)
        except headless.HeadlessError as error:
            raise NetworkError(str(error)) from None
        if not original and not stall:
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


# --- playthroughs ------------------------------------------------------------------------------------------------------

class Playthrough:
    """A saved playthrough's two sides for app/playthrough_check.py, by the playthrough's own frames (mGBA's, one later
    than the player's)."""

    WINDOW, STALLS, FILLS = WINDOW, STALLS, FILLS

    def __init__(self, runs: Runs):
        self.runs, self.locate, self.count = runs, runs.locate, 0

    def _dumps(self, run, points: list[int], **how) -> dict[int, bytes]:
        self.count += 1
        files = {n: self.runs.work / f"p{self.count}-{n:06d}" for n in points}
        run(max(points) - 1, dumps={n - 1: path for n, path in files.items() if n > 1}, **how)
        found = {n: path.read_bytes() for n, path in files.items() if path.is_file()}
        for path in files.values():
            path.unlink(missing_ok=True)
        return found

    def matched(self, points: list[int], *, original=(), stall: int = 0) -> dict[int, bytes]:
        return self._dumps(self.runs.c, points, original=original, stall=stall)

    def rom_alone(self, points: list[int], *, stall: int = 0, fill: int | None = None) -> dict[int, bytes]:
        return self._dumps(self.runs.rom_alone, points, stall=stall, fill=fill)


def playthrough(net, slug: str, proj, console, work: Path, *, inputs: str, frames: int, log, stop: threading.Event,
                report) -> Playthrough:
    return Playthrough(Runs(net, slug, proj, console, work, earlier(inputs), log, stop, report))


# --- pictures ---------------------------------------------------------------------------------------------------------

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
        found: dict[int, tuple[dict, bytes]] = {}  # differences so far: (entry, mGBA's picture)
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
            if not _matches(differ, near):
                beside_rom = _closest(ours, alone, tolerance)
                if _matches(*beside_rom[:2]):
                    differ, near = 0.0, None  # it is what the ROM's own code draws here
                elif not any(_matches(*_closest(p, console_frames, tolerance)[:2]) for p in alone):
                    results.append({**entry, "undecided": True})  # the two machines draw this moment differently
                    continue
            entry.update(differ_pct=round(differ, 3), near_pct=None if near is None else round(near, 3))
            if not _matches(differ, near):
                found[n] = entry, theirs
            results.append(entry)
        for stall in STALLS if found else ():
            runs.step(f"Seeing whether the differences depend on timing: {stall} idle cycles a frame")
            runs.c(max(found), stall=stall, pictures=_files(work, f"c{stall}-", found))
            beside = {m for n in found for m in around(n)}
            runs.rom_alone(max(beside), stall=stall, pictures=_files(work, f"a{stall}-", beside))
            for n, (entry, _) in list(found.items()):
                alone, console_frames = others[n]
                later_c = _read(work / f"c{stall}-{n:06d}")
                later_rom = [p for m in around(n) if (p := _read(work / f"a{stall}-{m:06d}"))]
                others[n][0].extend(later_rom)
                if (later_c is None or _matches(*_closest(later_c, [*alone, *console_frames], tolerance)[:2])
                        or later_rom and _matches(*_closest(_read(work / f"c{n:06d}"), later_rom, tolerance)[:2])):
                    del found[n]
                    for key in ("differ_pct", "near_pct"):
                        del entry[key]
                    entry["undecided"] = True
        for n, (entry, theirs) in found.items():
            entry["file"] = f"frame{n:06d}.png"
            a, b = _rgb(theirs), _rgb(_read(work / f"c{n:06d}"))
            images.side_by_side(out / entry["file"], [(emulator.WIDTH, emulator.HEIGHT, a), (emulator.WIDTH, emulator.HEIGHT, b),
                                                       (emulator.WIDTH, emulator.HEIGHT, images.difference(a, b))])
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


def in_ram(address: int) -> bool:
    """Whether this is a variable's address: EWRAM or IWRAM (a dump holds the video memories too, which aren't structs)."""
    return address >> 24 in (2, 3) and emulator.offset_of(address) is not None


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
    unstable: set[str] = set()  # fields mGBA and the ROM alone disagree on somewhere in the run
    for n in chosen:
        mine = values(work / f"c{n:06d}")
        alone = [v for m in around(n) if (v := values(work / f"a{m:06d}")) is not None]
        references = {m: v for m in around(n) if (v := values(work / f"r{m:06d}")) is not None}
        if mine is None or not alone or n not in references:
            continue
        ours[n] = mine
        theirs[n] = dict(references[n])
        allowed[n] = {}
        for k in mine:
            of_rom, of_mgba = {v.get(k) for v in alone}, {v.get(k) for v in references.values()}
            allowed[n][k] = of_rom | of_mgba
            if not of_rom & of_mgba:
                unstable.add(k)
    def differing() -> list[tuple[int, str]]:
        return [(n, k) for n, mine in ours.items() for k, value in mine.items() if k not in unstable and value not in allowed[n][k]]

    unfilled: list[dict] = []
    if found := differing():
        runs.step("Seeing whether the differences come from memory the game never filled")
        frames = {m for n in ours for m in around(n)}
        filled = []
        for byte in FILLS:
            runs.rom_alone(max(frames), fill=byte, dumps=_files(work, f"f{byte:02x}-", frames))
            filled.append({m: values(work / f"f{byte:02x}-{m:06d}") or {} for m in frames})
        plain = {m: values(work / f"a{m:06d}") or {} for m in frames}
        for k in sorted({k for _, k in found}):
            if any(len({run[m][k] for run in (plain, *filled) if k in run[m]}) > 1 for m in frames):
                n = min(n for n, key in found if key == k)
                unfilled.append({"key": k, "frame": n, "console": theirs[n].get(k), "port": ours[n][k]})
        unfilled.sort(key=lambda u: (u["frame"], u["key"]))
        unjudged = {u["key"] for u in unfilled}
        unstable |= unjudged
    else:
        unjudged = set()

    for stall in STALLS:
        if not (found := differing()):
            break
        runs.step(f"Seeing whether the differences depend on timing: {stall} idle cycles a frame")
        frames = {n for n, _ in found}
        runs.c(max(frames), stall=stall, dumps=_files(work, f"c{stall}-", frames))
        beside = {m for n in frames for m in around(n)}
        runs.rom_alone(max(beside), stall=stall, dumps=_files(work, f"a{stall}-", beside))
        later_c = {n: values(work / f"c{stall}-{n:06d}") or {} for n in frames}
        later_rom = {m: values(work / f"a{stall}-{m:06d}") or {} for m in beside}
        for n, k in found:
            of_rom = {later_rom[m].get(k) for m in around(n)}
            if later_c[n].get(k) in allowed[n][k] or ours[n][k] in of_rom:
                unstable.add(k)
            allowed[n][k] |= of_rom
    for n, mine in ours.items():
        for k, value in mine.items():
            if k in unstable or value in allowed[n][k]:
                theirs[n][k] = value

    def locate(first: dict) -> dict | None:
        n, key = first["frame"], first["key"]

        def persists(original) -> bool:
            path = work / f"b{n:06d}"
            runs.step(f"Looking for the function: frame {n} with {len(original)} switched off")
            path.unlink(missing_ok=True)
            runs.c(n, original=original, dumps={n: path})
            return values(path).get(key) not in allowed[n][key]

        return runs.locate(persists)

    return {"console": theirs, "port": ours, "moments": len(chosen), "locate": locate, "machine": len(unstable - unjudged),
            "unfilled": unfilled}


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
    kept, undecided = [], 0
    for d in result["list"]:
        if "window" not in d:
            if own_start and d["kind"] in ("late", "early") or own_rate and d["kind"] == "rate":
                kept.append(d)
        elif _unlike(mine, alone, max(d["at"] + applied, 0.0)):
            if _unlike(alone, reference, d["at"]):
                undecided += 1  # the two machines sound different here themselves
            else:
                kept.append(d)
    by_kind: dict[str, dict] = {}
    for d in kept:
        k = by_kind.setdefault(d["kind"], {"count": 0, "first_at": d["at"]})
        k["count"] += 1
    windows = sum(1 for d in kept if "window" in d)
    result.update(list=kept, by_kind=by_kind, differences=len(kept), differing_windows=windows,
                  same=result["sounding"] - windows - undecided, first=kept[0] if kept else None, machine=undecided)
    return {"result": result, "mine": lined, "offset": applied}


def steady(judged: dict, later_c, later_rom, alone, reference, mine) -> None:
    """Drop the windows of `judge`'s result that a change of timing explains: your C, run later, sounds like one of the
    two there, or the ROM alone, run later, sounds like your C."""
    result = judged["result"]
    kept = []
    for d in result["list"]:
        if "window" in d:
            at = max(d["at"] + judged["offset"], 0.0)
            if not (_unlike(later_c, alone, at) and _unlike(later_c, reference, d["at"]) and _unlike(mine, later_rom, at)):
                result["machine"] += 1
                continue
        kept.append(d)
    by_kind: dict[str, dict] = {}
    for d in kept:
        k = by_kind.setdefault(d["kind"], {"count": 0, "first_at": d["at"]})
        k["count"] += 1
    windows = sum(1 for d in kept if "window" in d)
    result.update(list=kept, by_kind=by_kind, differences=len(kept), differing_windows=windows,
                  first=kept[0] if kept else None)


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
    for stall in STALLS:
        if not any("window" in d for d in judged["result"]["list"]):
            break
        runs.step(f"Seeing whether the differences depend on timing: {stall} idle cycles a frame")
        runs.c(frames, stall=stall, audio=work / "c-later.raw")
        runs.rom_alone(frames, stall=stall, audio=work / "a-later.raw")
        steady(judged, _track(work / "c-later.raw"), _track(work / "a-later.raw"), alone, reference, mine)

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
