"""Does a function behave like the original? (docs/N64RECOMP.md, phase 1; docs/PORTING.md; the compare_behaviour tool)

Matching proves bytes, not behaviour in a port: C that matches can still do something else once another compiler
builds it (the backwards race start: a $v0 lost through a void function). This runs a function's real calls both
ways and compares what each did:

1. the user's ROM in the console's reversing emulator (Console.emulator) stops at the function's first calls and
   records each one's registers and memory;
2. the console's `Console.behaviour` part (consoles/n64/behaviour.py, consoles/gba/behaviour.py) runs each recorded
   call on the original's code and on the project's C as a port builds it;
3. their results and the memory each left are compared, the stack below the call's aside;
4. a call that agrees is run again with its arguments and the fields they reach changed, the same way for the same
   seed (behaviour_variations.py): branches the recorded call didn't take. A difference there is reported apart, since
   the game may never reach the changed state.

This half is the same for every console: what is recorded, the answer the tool gives, and Check behaviour over every
matched function. Recordings and results go in the project's build folder (derived from the ROM: git ignores it).
"""
from __future__ import annotations

import concurrent.futures
import os
import shutil
import threading
import time
from pathlib import Path

from ..network import IN_BUILD, NetworkError
from . import behaviour_variations as variations

WAIT = 40.0  # seconds a tool call waits, under the MCP gateway's deadline (docs/MCP_GATEWAY.md)
KEEP = 1800.0
_runs: dict[tuple, dict] = {}
_lock = threading.Lock()


def later(key: tuple, work, wait: float | None = None) -> tuple[bool, object]:
    """Run `work()` once per key in the background; (True, its result) when it finished within `wait` seconds (or
    had already), else (False, seconds so far). A failure is raised to the call that collects it, and the next call
    with the same key starts again. Finished results are kept KEEP seconds."""
    now = time.monotonic()
    with _lock:
        for k in [k for k, r in _runs.items() if r.get("done") and now - r["done"] > KEEP]:
            del _runs[k]
        entry = _runs.get(key)
        if entry is None or entry.get("error") is not None and entry.get("collected"):
            entry = _runs[key] = {"started": now, "event": threading.Event()}

            def go(entry=entry):
                try:
                    entry["result"] = work()
                except Exception as error:  # (said to the caller; the next call starts again)
                    entry["error"] = error
                entry["done"] = time.monotonic()
                entry["event"].set()
            threading.Thread(target=go, name="decomp-later", daemon=True).start()
    entry["event"].wait(WAIT if wait is None else wait)
    if not entry["event"].is_set():
        return False, time.monotonic() - entry["started"]
    if entry.get("error") is not None:
        entry["collected"] = True
        raise entry["error"]
    return True, entry["result"]


def _project(net, slug: str):
    with net.progress.view():
        proj = net.project_row(slug)
        console = net.console(proj)
        symbols = net.symbols(proj["id"])
    if "behaviour" not in console.emulator_checks or console.behaviour is None:
        raise NetworkError(f"{console.name} has no behaviour check in decompdecomp yet (it needs a reversing emulator "
                           "that records calls and a way to replay them): behaviour is checked on N64 and GBA games for "
                           "now")
    if not net.is_rom(proj):
        raise NetworkError("Behaviour is checked on projects imported from a ROM")
    return proj, console, symbols


def _emulate(console, rom, vis, **kw):
    """The reference emulator's run, its errors as ones the user or agent can act on."""
    try:
        return console.emulator.run(rom, vis, **kw)
    except getattr(console.emulator, "EmulatorError", ()) as error:
        raise NetworkError(str(error)) from error


def compare(net, slug: str, function: str, calls: int = 3, vis: int = 3600, from_vi: int = 0, input: str = "",
            expansion_pak: bool = False, vary: int = variations.COUNT, seed: int = variations.SEED,
            log=lambda *a: None) -> str:
    proj, console, symbols = _project(net, slug)
    side_of = console.behaviour
    with net.progress.view():
        row = net.project_store(proj["id"]).one(
            f"SELECT name, vram, status FROM functions WHERE project_id=? AND name=? AND {IN_BUILD}", proj["id"],
            function)
    if row is None or row["vram"] is None:
        raise NetworkError(f"no function {function!r} in this game: give a function's name as list_functions shows it")
    vram = row["vram"]
    root = Path(proj["root"])
    folder = root / "build" / "behaviour" / function
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    console.emulator.ensure(log)
    log(f"recording {function}'s first {calls} calls in the reversing emulator")
    from .analysis_image import original_path
    rom = original_path(proj, net.cfg(proj))
    run = _emulate(console, rom, vis, inputs=input.strip(), breaks=[vram], report_from=from_vi,
                   expansion_pak=expansion_pak, record=(folder, calls), timeout=1500)
    if not run.recorded:
        return (f"{function} wasn't called in {side_of.UNIT + ' ' + str(from_vi) + ' to ' if from_vi else 'the first '}"
                f"{run.vis} {side_of.UNIT} of the game: give input to reach where it runs, more {side_of.UNIT}, or a "
                "later from_vi.")
    try:  # the same recordings tell what the arguments were (app/call_hints.py); never a reason to fail the comparison
        from . import call_hints
        fn_row = net.project_store(proj["id"]).one("SELECT * FROM functions WHERE project_id=? AND name=?", proj["id"], function)
        call_hints.derive(net, proj, fn_row, run.recorded)
    except Exception:  # noqa: BLE001
        pass
    side = side_of.prepare(net, slug, proj, console, log)
    lines = [f"{function} ({row['status']}), {len(run.recorded)} calls recorded on the console"
             + (f" from {side_of.UNIT} {from_vi}" if from_vi else "") + f", {side_of.INTRO}"]
    same = unsure = varied = 0
    planner = variations.Planner(net, proj, console, side_of)
    until = time.monotonic() + variations.SECONDS  # (for the function: its first calls may use all of it)
    for i, base in enumerate(run.recorded):
        verdict, found, info = side_of.check(side, function, vram, base, symbols.label)
        head = f"- call {i + 1} ({side_of.heading(info)})"
        reached = side_of.reached(info)
        if verdict in ("error", "inconclusive"):
            unsure += verdict == "inconclusive"
            lines.append(f"{head}: " + ("inconclusive: " if verdict == "inconclusive" else "") + "; ".join(found))
        elif verdict == "differs":
            lines.append(f"{head}: differs{reached}")
            lines += [f"    {f}" for f in found]
        else:
            same += 1
            lines.append(f"{head}: the same, {side_of.result(info)}{reached}")
            if vary and not info.get("runtime"):  # (the runtime's stubs would answer for the variations too)
                out = variations.run(planner, side, function, vram, base, symbols.label, i + 1, seed=seed, count=vary,
                                     seconds=max(0.0, until - time.monotonic()))
                varied += out.differs is not None
                lines += variations.lines(out, i + 1)
        lines += [f"    note: {n}" for n in info.get("notes", [])]
    lines.append(f"{same} of {len(run.recorded)} calls behave the same"
                 + (f", {unsure} can't be told" if unsure else "") + "."
                 + ("" if same + unsure == len(run.recorded) else f" {side_of.MEANS}"))
    if varied:
        lines.append(f"Variations of {varied} call{'s' if varied != 1 else ''} differ: the values above were changed by "
                     "decompdecomp, so the game may never pass them. Check against its callers before changing the C. The "
                     f"same arguments with seed={seed} give the same variations.")
    return "\n".join(lines)


CHUNK = 4096  # functions recorded per emulator run at most (its MAX_BREAKS may say fewer)
WORKERS = max(1, min(8, (os.cpu_count() or 2) - 1))  # calls compared at once


def results_file(root: Path) -> Path:
    return Path(root) / "build" / "behaviour" / "batch.json"


def batch(net, slug: str, vis: int = 3600, input: str = "", expansion_pak: bool = False,
          vary: int = variations.BATCH_COUNT, seed: int = variations.SEED, log=print) -> dict:
    """Check behaviour (Porting): every matched function's first call in the first `vis` VIs, recorded in chunks,
    each run both ways, then `vary` variations of each that agrees. Results are saved after every chunk (results_file), each with its function's matched C: a
    run stopped or started again checks only what is new or changed; other settings check everything again."""
    import hashlib
    import json
    proj, console, symbols = _project(net, slug)
    side_of = console.behaviour
    stop = getattr(log, "cancel_event", None) or threading.Event()
    report = getattr(log, "progress", None) or (lambda value: None)
    root = Path(proj["root"])
    from .analysis_image import original_path
    rom = original_path(proj, net.cfg(proj))
    settings = {"vis": int(vis), "input": input.strip(), "expansion_pak": bool(expansion_pak),
                "variations": int(vary), "seed": int(seed)}
    with net.progress.view():
        rows = net.project_store(proj["id"]).all(
            f"SELECT name, vram, matched_source FROM functions WHERE project_id=? AND status='matched' AND {IN_BUILD} "
            "AND vram IS NOT NULL ORDER BY vram", proj["id"])
    path = results_file(root)
    try:
        saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        saved = {}
    results = saved.get("functions", {}) if saved.get("settings") == settings else {}
    source = {r["name"]: hashlib.sha256((r["matched_source"] or "").encode()).hexdigest()[:16] for r in rows}
    todo = [r for r in rows if results.get(r["name"], {}).get("source") != source[r["name"]]]
    results = {n: v for n, v in results.items() if n in source}

    def save():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"settings": settings, "unit": side_of.UNIT, "at": time.time(),
                                   "functions": results}, indent=1), encoding="utf-8")
        os.replace(tmp, path)

    log(f"{len(rows)} matched functions; {len(rows) - len(todo)} checked already, {len(todo)} to check")
    if not todo:
        save()
        return summary(root)
    console.emulator.ensure(log)
    report({"phase": "Building what each recorded call runs", "step": 1, "steps": 2})
    side = side_of.prepare(net, slug, proj, console, log, stop.is_set)
    planner = variations.Planner(net, proj, console, side_of)
    lock = threading.Lock()
    work = root / "build" / "behaviour" / "batch"
    chunk_size = min(CHUNK, getattr(console.emulator, "MAX_BREAKS", CHUNK))
    done = 0
    stopped = "Stopped: the functions checked so far are saved; Check behaviour goes on from there."
    for at in range(0, len(todo), chunk_size):
        if stop.is_set():
            raise NetworkError(stopped)
        chunk = todo[at:at + chunk_size]
        by_vram = {r["vram"]: r for r in chunk}
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        log(f"running the game to record the first call of {len(chunk)} functions"
            + (f" ({at + 1}-{at + len(chunk)} of {len(todo)})" if len(chunk) < len(todo) else ""))

        arrived: set[int] = set()
        # (the emulation waits for the comparisons, and has an hour: half of it at most for variations)
        seconds = min(variations.BATCH_SECONDS, 1800 * WORKERS / len(chunk))

        def compare_one(base: Path, by_vram=by_vram, arrived=arrived, seconds=seconds) -> None:
            nonlocal done
            try:
                vram = int(base.name.split("_")[0], 16)
                with lock:
                    arrived.add(vram)
                r = by_vram.get(vram)
                if r is not None and not stop.is_set():
                    verdict, found, info = side_of.check(side, r["name"], r["vram"], base, symbols.label)
                    out = None
                    if vary and verdict == "same" and not info["runtime"]:
                        out = variations.run(planner, side, r["name"], r["vram"], base, symbols.label, 1, seed=seed,
                                             count=vary, seconds=seconds, stop=stop.is_set)
                        if stop.is_set() and not out.differs and out.ran < vary:
                            return  # its variations weren't all run: checked again next time
                    with lock:
                        results[r["name"]] = {"source": source[r["name"]], "vram": r["vram"], "verdict": verdict,
                                              "found": found[:6], "runtime": info["runtime"],
                                              "notes": info.get("notes", [])[:3]}
                        if out is not None:
                            results[r["name"]]["variations"] = out.saved()
                        done += 1
                        report({"phase": "Running the game and comparing each function's first call", "step": 2,
                                "steps": 2, "done": done, "total": len(todo)})
                        if done % 32 == 0:
                            save()
            finally:
                for f in base.parent.glob(base.name + ".*"):
                    f.unlink(missing_ok=True)  # megabytes each: only the verdict is kept

        # each recording compared as it comes, several at once (most of a call is starting the port's program);
        # the emulation waits while the pool has its fill of recordings (EMU_RECORD_PENDING, three files each)
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            try:
                _emulate(console, rom, vis, inputs=input.strip(), breaks=list(by_vram), expansion_pak=expansion_pak,
                         record=(work, 1), timeout=3600, stop=stop.is_set, pending=3 * WORKERS,
                         on_record=lambda base: pool.submit(compare_one, base))
            except Exception:
                pool.shutdown(wait=True, cancel_futures=True)
                save()
                if stop.is_set():
                    raise NetworkError(stopped) from None
                raise
        if stop.is_set():  # recorded but not compared yet: still to do next time, not "not reached"
            save()
            raise NetworkError(stopped)
        for r in chunk:
            if r["vram"] not in arrived:
                results[r["name"]] = {"source": source[r["name"]], "vram": r["vram"], "verdict": "not reached"}
        save()
        counts = summary(root)
        log(f"{counts['same']} the same, {counts['differs']} differ, {counts['not_reached']} not reached, "
            f"{counts['errors']} couldn't run"
            + (f", {counts['inconclusive']} can't be told" if counts["inconclusive"] else "")
            + (f"; {len(counts['variations']['differing'])} the same on the recorded call differ on a variation of it"
               if counts["variations"] else ""))
    shutil.rmtree(work, ignore_errors=True)
    return summary(root)


def attempts(net, slug: str, sources: dict[str, str], vis: int, input: str, work: Path, calls: int = 3, log=print) -> dict[str, str]:
    """{function: verdict} for saved C that doesn't match (`sources`), each compared as Check behaviour compares matched C, on the
    function's first `calls` calls in the first `vis` VIs: "differs" when any call does, "same" when one can be told and none
    differs, else "inconclusive", "error" or "not reached". Nothing is saved in the project's database."""
    proj, console, symbols = _project(net, slug)
    side_of = console.behaviour
    stop = getattr(log, "cancel_event", None) or threading.Event()
    report = getattr(log, "progress", None) or (lambda value: None)
    from .analysis_image import original_path
    rom = original_path(proj, net.cfg(proj))
    with net.progress.view():
        rows = net.project_store(proj["id"]).all(f"SELECT name, vram FROM functions WHERE project_id=? AND {IN_BUILD} AND vram IS NOT NULL", proj["id"])
    at = {r["vram"]: r["name"] for r in rows if r["name"] in sources}
    if not at:
        return {}
    console.emulator.ensure(log)
    side = side_of.prepare(net, slug, proj, console, log, stop.is_set, attempts=sources)
    found: dict[str, list[str]] = {name: [] for name in at.values()}
    lock = threading.Lock()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    done = 0

    def compare_one(base: Path) -> None:
        nonlocal done
        try:
            vram = int(base.name.split("_")[0], 16)
            if (name := at.get(vram)) is None or stop.is_set():
                return
            verdict = side_of.check(side, name, vram, base, symbols.label)[0] if "differs" not in found[name] else "differs"
            with lock:
                found[name].append(verdict)
                done += 1
                report({"phase": "Comparing saved C with the original", "done": done, "total": len(at) * calls})
        finally:
            for f in base.parent.glob(base.name + ".*"):
                f.unlink(missing_ok=True)

    log(f"running the game to record calls of {len(at):,} functions whose saved C doesn't match")
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        try:
            _emulate(console, rom, vis, inputs=input, breaks=sorted(at), record=(work, calls), timeout=3600, stop=stop.is_set,
                     pending=3 * WORKERS, on_record=lambda base: pool.submit(compare_one, base))
        except Exception:
            pool.shutdown(wait=True, cancel_futures=True)
            raise
    shutil.rmtree(work, ignore_errors=True)
    if stop.is_set():
        raise NetworkError("Stopped.")

    def verdict(all_of: list[str]) -> str:
        return next((v for v in ("differs", "same", "inconclusive", "error") if v in all_of), "not reached")

    return {name: verdict(all_of) for name, all_of in found.items()}


def summary(root: Path) -> dict | None:
    """The last Check behaviour's results, counted (Port readiness): None before one ran."""
    import json
    path = results_file(root)
    try:
        saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except ValueError:
        return None
    if not saved:
        return None
    fns = saved.get("functions", {})
    count = lambda v: sum(1 for e in fns.values() if e.get("verdict") == v)  # noqa: E731
    differs = sorted((n for n, e in fns.items() if e.get("verdict") == "differs"), key=lambda n: fns[n].get("vram", 0))
    return {"at": saved.get("at"), "settings": saved.get("settings"), "checked": len(fns), "same": count("same"),
            "return_addresses": sum(1 for e in fns.values() if e.get("verdict") == "same" and e.get("notes")),
            "differs": len(differs), "not_reached": count("not reached"), "errors": count("error"),
            "inconclusive": count("inconclusive"), "unit": saved.get("unit", "VIs"),
            "examples": [f"{n}: {(fns[n].get('found') or ['differs'])[0]}" for n in differs[:8]],
            "functions_differing": differs, "variations": _varied(fns)}


def _varied(fns: dict) -> dict | None:
    """What the variations of the recorded calls gave, apart from the calls' own counts: None when none were asked for."""
    varied = {n: e["variations"] for n, e in fns.items() if (e.get("variations") or {}).get("ran")}
    if not varied:
        return None
    return {"functions": len(varied), "ran": sum(v["ran"] for v in varied.values()),
            "inconclusive": sum(v["inconclusive"] for v in varied.values()),
            "differing": [{"name": n, "seed": v["seed"], **v["differs"]} for n, v in
                          sorted(varied.items(), key=lambda item: fns[item[0]].get("vram", 0)) if v.get("differs")]}


def answer(net, slug: str, function: str, calls: int = 3, vis: int = 3600, from_vi: int = 0, input: str = "",
           expansion_pak: bool = False, vary: int = variations.COUNT, seed: int = variations.SEED) -> str:
    """The tool's answer: the comparison, or "still running" when it outlasts a call (the same call collects it)."""
    calls = max(1, min(int(calls), 8))
    vis, from_vi, vary, seed = int(vis), int(from_vi), max(0, min(int(vary), variations.MOST)), int(seed)
    if not 1 <= vis <= 60 * 60 * 5 or not 0 <= from_vi < vis:
        raise NetworkError("vis is 1 to 18000 (60 a second), and from_vi below it")
    key = ("behaviour", slug, function, calls, vis, from_vi, input.strip(), bool(expansion_pak), vary, seed)
    done, value = later(key, lambda: compare(net, slug, function, calls, vis, from_vi, input, expansion_pak, vary, seed))
    if not done:
        return (f"Still running ({value:.0f} s so far: recording the calls, then building what they run the first "
                "time). Call compare_behaviour again with the same arguments for the result.")
    return value
