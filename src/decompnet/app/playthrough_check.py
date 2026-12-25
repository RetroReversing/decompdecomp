"""Check a saved playthrough against the matched C (Porting tab, "Playthrough script"): the same script and the same
memory expectations (port/playthrough.py's milestones), run in the build that plays your C.

A playthrough is made in the reference emulator, and the machine that plays the C is another one, so a checkpoint that
fails is the C's to answer for only by proof: the same machine with the ROM alone must reach it, what it reads must not
come from memory the game never filled, and it must still hold up when both run a little later (the console's part says
how: `Console.accuracy.playthrough`, which returns an object with `WINDOW`, `STALLS`, `FILLS`, `matched`, `rom_alone`
and `locate`; the frames are the playthrough's own). Then the first failed checkpoint is traced to a function by switching
matched functions back to the ROM's code."""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

from ..network import NetworkError
from ..port import playthrough
from . import accuracy

PASSED, FAILED, UNDECIDED = "passed", "failed", "undecided"


def folder(root: Path) -> Path:
    return Path(root) / "build" / "playthrough-check"


def results_file(root: Path, playthrough_id: str) -> Path:
    return folder(root) / f"{playthrough._clean_id(playthrough_id)}.json"


def offered(console) -> bool:
    return console.accuracy is not None and hasattr(console.accuracy, "playthrough")


def judge(sides, milestones: list[dict], evaluate, step) -> tuple[list[dict], dict | None]:
    """(a result for each milestone, the function the first failed one is traced to). `evaluate(memory, checks)` is
    playthrough.evaluate_checks for this console."""
    def around(vi: int) -> list[int]:
        return list(range(max(vi - sides.WINDOW, 1), vi + sides.WINDOW + 1))

    def held(dumps: dict, milestone: dict) -> int | None:
        """The frame near the milestone's at which all its checks hold."""
        return next((v for v in sorted(around(milestone["vi"]), key=lambda v: abs(v - milestone["vi"]))
                     if v in dumps and evaluate(dumps[v], milestone["checks"])[0]), None)

    def read(dumps: dict, milestone: dict) -> list:
        return [[r["actual"] for r in evaluate(dumps[v], milestone["checks"])[1]] for v in around(milestone["vi"]) if v in dumps]

    def points(chosen) -> list[int]:
        return sorted({v for m in chosen for v in around(m["vi"])})

    step("Running your C through the playthrough")
    ours = sides.matched(points(milestones))
    results, wrong = [], []
    for m in milestones:
        missing = m["vi"] not in ours
        values = [] if missing else evaluate(ours[m["vi"]], m["checks"])[1]
        entry = {"name": m.get("name") or "", "vi": m["vi"], "status": PASSED, "why": "",
                 "checks": [{"symbol": r["symbol"], "op": r["op"], "expected": r["value"], "actual": r["actual"],
                             "passed": r["passed"]} for r in values]}
        results.append(entry)
        if held(ours, m) is None:
            wrong.append((entry, m))

    def undecided(entry, why: str) -> None:
        entry.update(status=UNDECIDED, why=why)

    if wrong:
        step("Running the ROM alone: is each failed checkpoint reached without your C?")
        alone = sides.rom_alone(points(m for _, m in wrong))
        for entry, m in list(wrong):
            if held(alone, m) is None:
                undecided(entry, "The ROM alone, on the machine that plays your C, doesn't reach it either, so the script "
                                 "goes another way there than in the emulator it was made in.")
                wrong.remove((entry, m))
    if wrong:
        step("Seeing whether a failed checkpoint reads memory the game never filled")
        filled = [sides.rom_alone(points(m for _, m in wrong), fill=byte) for byte in sides.FILLS]
        for entry, m in list(wrong):
            if any(read(run, m) != read(alone, m) for run in filled):
                undecided(entry, "Depends on memory the game never filled: the ROM alone reads other values when its new "
                                 "local variables hold other bytes.")
                wrong.remove((entry, m))
    for stall in sides.STALLS:
        if not wrong:
            break
        step(f"Seeing whether the failures depend on timing: {stall} idle cycles a frame")
        later = sides.matched(points(m for _, m in wrong), stall=stall)
        later_rom = sides.rom_alone(points(m for _, m in wrong), stall=stall)
        for entry, m in list(wrong):
            if held(later, m) is not None or held(later_rom, m) is None:
                undecided(entry, "Depends on exact timing: it comes out otherwise when both run a little later.")
                wrong.remove((entry, m))
    for entry, _ in wrong:
        entry.update(status=FAILED, why="The ROM alone reaches it and your C doesn't.")
    located = None
    if wrong:
        _, first = wrong[0]

        def persists(original) -> bool:
            step(f"Looking for the function: \"{first.get('name')}\" with {len(original)} switched off")
            return held(sides.matched(points([first]), original=original), first) is None

        located = sides.locate(persists)
    return results, located


def checkpoints(saved: dict) -> list[dict]:
    """The milestones a run can be judged by, first frame first."""
    return sorted((m for m in saved.get("milestones") or [] if m.get("checks") and m.get("vi")), key=lambda m: m["vi"])


def check(net, slug: str, playthrough_id: str = playthrough.DEFAULT_ID, log=print) -> dict:
    """Run a saved playthrough's checkpoints against the matched C (a background job): the summary, saved."""
    with net.progress.view():
        proj = net.project_row(slug)
        console = net.console(proj)
    if not net.is_rom(proj) or not offered(console):
        raise NetworkError(f"{console.name} can't check a playthrough against matched C yet (ROADMAP.md).")
    saved = playthrough.read(net, slug, playthrough_id)
    milestones = checkpoints(saved)
    if not milestones:
        raise NetworkError(f"\"{saved['name']}\" has no checkpoints to verify: a playthrough agent records them, with the "
                           "memory each one expects. A recording alone can be copied into the porting checks instead.")
    part = accuracy.part(net, proj, console, "state", "state", log)
    stop = getattr(log, "cancel_event", None) or threading.Event()
    report = getattr(log, "progress", None) or (lambda value: None)
    pad = playthrough.machine(net, slug)
    big_endian = bool(proj["big_endian"])
    root = Path(proj["root"])
    out = folder(root)
    path = results_file(root, saved["id"])
    path.unlink(missing_ok=True)
    work = out / "work"
    try:
        sides = part.playthrough(net, slug, proj, console, work, inputs=saved["inputs"],
                                 frames=max(m["vi"] for m in milestones), log=log, stop=stop, report=report)

        def evaluate(memory, checks):
            return playthrough.evaluate_checks(memory, checks, big_endian=big_endian, offset_of=pad.offset_of)

        def step(phase: str) -> None:
            if stop.is_set():
                raise NetworkError("Stopped: nothing was kept for this run.")
            log(phase)
            report({"phase": phase})

        results, located = judge(sides, milestones, evaluate, step)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if stop.is_set():
        raise NetworkError("Stopped: nothing was kept for this run.")
    out.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": time.time(), "id": saved["id"], "name": saved["name"], "inputs": saved["inputs"],
                               "milestones": milestones, "results": results, "located": located}, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    found = summary(root, saved)
    log(found["sentence"])
    return found


def summary(root: Path, saved: dict) -> dict | None:
    """The last check of this playthrough, for the Porting tab: None before one ran, or once its script or its
    checkpoints changed."""
    try:
        done = json.loads(results_file(root, saved["id"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if done.get("inputs") != saved.get("inputs") or done.get("milestones") != checkpoints(saved):
        return None
    results = done["results"]
    count = {status: sum(r["status"] == status for r in results) for status in (PASSED, FAILED, UNDECIDED)}
    text = f"{count[PASSED]} of {len(results)} checkpoints reached with your C"
    if count[UNDECIDED]:
        text += f", {count[UNDECIDED]} can't be judged"
    first = next((r for r in results if r["status"] == FAILED), None)
    if first:
        text += f"; \"{first['name']}\" (frame {first['vi']}) is the first that fails"
    found = accuracy.located_sentence(done.get("located"))
    return {"at": done["at"], "results": results, "located": done.get("located"), "total": len(results), **count,
            "sentence": f"{text}.{' ' + found if found else ''}"}
