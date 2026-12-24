"""Does the port sound like the console? (Check sound, Porting tab; docs/PORTING.md, "Comparing sound")

Runs the ROM in the reversing emulator and the port through the same controller script (port/frame_compare.run_both, as
Check pictures and Check state do), each side logging every buffer it hands its audio interface with the retrace it was
queued at, and compares the two (port/sound_compare.py): the first quarter second that differs and how (the port silent
where the console plays, another loudness, another spectrum, clipping, another sample rate, a later start). The logs, both
sides' sound as WAV files, a short clip of each around the first differences to listen to, and the result stay in the
project's build folder (derived from the ROM: git ignores it, and nothing of it is committed)."""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

from ..network import NetworkError
from ..port import sound_compare as sc
from . import accuracy

FIRST = 600  # graphics tasks the game has run before sound is compared (it has loaded its save and started its music)


def folder(root: Path) -> Path:
    return Path(root) / "build" / "sound"


def results_file(root: Path) -> Path:
    return folder(root) / "results.json"


def points(tasks: int) -> list[int]:
    """The graphics tasks the run is read at: the end of the run (the sound is logged all the way there)."""
    return [max(int(tasks), 2)]


def check(net, slug: str, tasks: int, inputs: str, align: bool = True, dev_boot: bool = False, log=print) -> dict:
    """Run the comparison (a background job): the summary, saved in results_file."""
    with net.progress.view():
        proj = net.project_row(slug)
        console = net.console(proj)
    part = accuracy.part(net, proj, console, "sound", "sound", log)
    stop = getattr(log, "cancel_event", None) or threading.Event()
    report = getattr(log, "progress", None) or (lambda value: None)
    root = Path(proj["root"])
    out = folder(root)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    try:
        heard = part.sound(net, slug, proj, console, out, tasks=tasks, inputs=inputs, align=align, dev_boot=dev_boot, log=log,
                           stop=stop, report=report)
        tracks, result = heard["tracks"], heard["result"]
        located = heard["locate"](result["first"]) if result["first"] and heard.get("locate") else None
    finally:
        shutil.rmtree(out / "work", ignore_errors=True)
    if stop.is_set():
        raise NetworkError("Stopped: no sound was kept for this run.")
    names = ("console", "port")
    for name, track in zip(names, tracks):
        sc.write_wav(out / f"{name}.wav", track)
    clips: dict[str, dict] = {}
    seen: set[int] = set()
    for d in result["list"]:
        if len(clips) >= sc.CLIPS:
            break
        key = int(d["at"] / sc.WINDOW)
        if key in seen:
            continue
        seen.add(key)
        a, b = max(d["at"] - sc.CLIP_PAD, 0.0), d["at"] + sc.WINDOW + sc.CLIP_PAD
        for name, track in zip(names, tracks):
            sc.write_wav(out / f"clip_{key}_{name}.wav", track, a, b)
        clips[str(key)] = {"from": a, "to": b}
    saved = {"at": time.time(), "settings": {"tasks": int(tasks), "input": inputs.strip(), "align": bool(align)},
             "vi_hz": heard["vi_hz"], "clips": clips, "side": part.OURS, "reference": part.REFERENCE, "located": located, "result": result}
    tmp = results_file(root).with_suffix(".tmp")
    tmp.write_text(json.dumps(saved, indent=1), encoding="utf-8")
    os.replace(tmp, results_file(root))
    counts = summary(root) or {}
    log(counts.get("sentence") or f"The sound matches the console's in all {counts.get('sounding', 0)} windows that sound")
    return counts


def _sentence(first: dict, saved: dict) -> str:
    """The first difference in words, and the function a console's part traced it to."""
    text = sc.describe(first).replace("the port", saved.get("side", "the port"))
    text = text.replace("the console", saved.get("reference", "the console"))
    found = accuracy.located_sentence(saved.get("located"))
    return f"{text} {found}" if found else text


def summary(root: Path) -> dict | None:
    """The last Check sound, for the Porting tab: None before one ran. `first` names the first difference (`sentence` says it
    in words), `list` the differences in time order (each with its `clip` key when a listening clip was written),
    `by_kind` how many of each kind there are and where each first appears."""
    path = results_file(root)
    try:
        saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except ValueError:
        return None
    if not saved:
        return None
    r = saved["result"]
    first = r.get("first")
    clips = saved.get("clips", {})
    items = []
    for d in r["list"]:
        key = str(int(d["at"] / sc.WINDOW))
        items.append({**d, "clip": key if key in clips else None})
    return {"at": saved.get("at"), "settings": saved.get("settings"), "seconds": r["seconds"], "windows": r["windows"],
            "sounding": r["sounding"], "same": r["same"], "differences": r["differences"], "first": first,
            "sentence": _sentence(first, saved) if first else None, "list": items, "by_kind": r["by_kind"], "rates": r["rates"],
            "located": saved.get("located"), "machine": r.get("machine", 0),
            "onset": r["onset"]}


def clip_path(root: Path, key: str, side: str) -> Path | None:
    """A listening clip of the last run (nothing outside the sound folder): `key` is the window number, `side` console or port."""
    if side not in ("console", "port") or not key.isdigit():
        return None
    path = folder(root) / f"clip_{int(key)}_{side}.wav"
    return path if path.is_file() else None
