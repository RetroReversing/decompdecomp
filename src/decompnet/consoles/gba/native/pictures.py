"""The native port's pictures against the console's: the program and mGBA take the same controller script, and their screens
are compared at moments spread over the run (docs/PORTING.md, "GBA: checking the native port").

The program has no emulated processor, so it is never cycle for cycle with the console: a moment counts as the same when
mGBA shows that picture within a few frames of it."""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

from .... import limits
from .. import accuracy, emulator
from .pipeline import BuildError, program

FRAMES = 5400
EVERY = 200
AROUND = 2  # frames of mGBA either side of the moment that the program's picture may be
TOLERANCE = 3  # pixels a scene drawn a frame apart may have moved
REPORT = "pictures.json"


def folder(out: Path) -> Path:
    return Path(out) / "pictures"


def check(out: Path, rom: Path, inputs: str, *, frames: int = FRAMES, reference, log=print, stop=lambda: False) -> dict:
    """Run the built program and mGBA (`reference`: the console's emulator module) and compare: the report, also kept in
    pictures/pictures.json with an image for each moment that differs (mGBA's picture, the port's and their difference)."""
    from ....port import frame_compare as images

    inputs = "".join(inputs.split())
    kept = folder(out)
    kept.mkdir(parents=True, exist_ok=True)
    for old in kept.glob("*"):
        old.unlink()
    step = max(min(EVERY, frames // 2), 1)
    moments = list(range(step, frames + 1, step))
    with tempfile.TemporaryDirectory(prefix="pictures-", dir=out) as tmp:
        work = Path(tmp)
        log("Running the native port")
        argv = [str(program(out)), str(rom), "--frames", str(moments[-1]), "--input", inputs, "--save", str(work / "port.sav")]
        for n in moments:
            argv += ["--picture", f"{n}:{work / f'c{n}'}"]
        proc = subprocess.Popen(limits.capped(argv), cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        until = time.monotonic() + 600
        while proc.poll() is None:
            if stop() or time.monotonic() > until:
                proc.kill()
                proc.communicate()
                raise BuildError("Stopped." if stop() else "The native port didn't finish the run in time.")
            try:
                proc.wait(0.3)
            except subprocess.TimeoutExpired:
                pass
        said = proc.communicate()[0].decode("utf-8", errors="replace").strip()
        log("Running the game in mGBA")
        wanted = {m: work / f"r{m}" for n in moments for m in range(max(n - AROUND, 1), n + AROUND + 1)}
        run = reference.run(rom, moments[-1] + AROUND + 1, inputs=accuracy.later(inputs), stop=stop,
                            pictures={n + 1: path for n, path in wanted.items()})
        if stop() or run.timed_out:
            raise BuildError("Stopped." if stop() else "mGBA didn't finish the run in time.")
        log("Comparing the pictures")
        differing, missing = [], []
        for n in moments:
            ours = accuracy._read(work / f"c{n}")
            theirs = [p for m in range(n - AROUND, n + AROUND + 1) if (p := accuracy._read(work / f"r{m}"))]
            if ours is None or not theirs:
                missing.append(n)
                continue
            differ, near, closest = accuracy._closest(ours, theirs, TOLERANCE)
            if accuracy._matches(differ, near):
                continue
            entry = {"task": n, "differ_pct": round(differ, 3), "near_pct": None if near is None else round(near, 3),
                     "file": f"frame{n:06d}.png", "function": None}
            a, b = accuracy._rgb(closest), accuracy._rgb(ours)
            images.side_by_side(kept / entry["file"], [(emulator.WIDTH, emulator.HEIGHT, a), (emulator.WIDTH, emulator.HEIGHT, b),
                                                        (emulator.WIDTH, emulator.HEIGHT, images.difference(a, b))])
            differing.append(entry)
    compared = len(moments) - len(missing)
    if not compared:
        raise BuildError(f"The native port gave no picture to compare. It said: {said[-300:] or 'nothing'}")
    report = {"at": time.time(), "compared": compared, "same": compared - len(differing), "differ": len(differing),
              "missing": len(missing), "differing": differing, "settings": {"input": inputs, "frames": frames, "tolerance": TOLERANCE}}
    report["sentence"] = f"{report['same']:,} of {compared:,} pictures match the console's, {report['differ']:,} differ."
    if missing:
        report["sentence"] += f" The port stopped before {len(missing):,} of the moments: {said.splitlines()[-1] if said else 'it said nothing'}."
    (kept / REPORT).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def load(out: Path) -> dict | None:
    try:
        return json.loads((folder(out) / REPORT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def image(out: Path, name: str) -> Path | None:
    path = folder(out) / Path(name).name
    return path if path.suffix == ".png" and path.is_file() else None
