"""A project's C compiled for this computer itself, with a hardware layer for the console around it: the port of a console that has
one of its own (Console.native_port; GBA: consoles/gba/native). The N64's direct port is port/pc_compile.py and port/pc_link.py.

`check` is Compile for PC: which functions don't compile for 64-bit, and what still has no C or no place, for Port readiness. It links
the game too: what is missing stops it when it gets there. `play` does the same, then opens the game in its window.

A function without a match may still run here from C saved for it that compiles and doesn't match. Nothing is changed by that: it
stays unmatched, the judge isn't involved, and the report counts it apart. Where the console has a behaviour check, such C is first
compared with the original on the calls the game makes (`_proofs`), and C that behaves differently is never used.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import threading
from pathlib import Path

from .. import toolchains
from ..network import IN_BUILD, NetworkError
from . import behaviour
from .function_names import canonical_source
from .matched_play import _inputs
from .recompile import _wait_until_playing, build_turn


def _kit(net, proj):
    kit = net.console(proj).native_port
    if kit is None or not net.is_rom(proj):
        raise NetworkError(f"{net.console(proj).name} has no native port of its own yet (ROADMAP.md).")
    return kit


TRIES = 4  # saved attempts of a function that are tried, best score first
ROUNDS = 3  # and compared with the original, when the one before behaves differently
PROOF_KEY = 2  # changes when a comparison could now end otherwise (2: address labels link)


def _draft_missing(net, proj, kit, functions: list[dict], log, stop) -> None:
    """The app's machine draft for each function without a match that has no saved C at all, made as the background drafter
    makes it (it isn't an attempt: nothing is judged or counted)."""
    if not net.can_draft(proj):
        return
    store = net.project_store(proj["id"])
    wanted = {f["name"] for f in functions if "c" not in f and f["status"] == "open" and kit.guessable(f["code"])}
    rows = [r for r in store.all(f"SELECT * FROM functions WHERE project_id=? AND {IN_BUILD} AND status='open' AND best_source IS NULL "
                                 "AND id NOT IN (SELECT function_id FROM attempts WHERE compiled=1)", proj["id"]) if r["name"] in wanted]
    for n, row in enumerate(rows):
        if stop():
            raise NetworkError("Stopped.")
        log(f"drafting {row['name']}, which has no saved C ({n + 1} of {len(rows)})")
        try:
            net._seed_for(row, proj)
        except Exception as error:  # one odd function must not stop the check (as in the background drafter)
            log(f"{row['name']}: no draft: {error}")


def _attempts(net, proj, kit, functions: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """{function: [(the saved C, its digest)]} for functions without a match that may use one: what compiles, best score first,
    then the machine draft."""
    pid, store = proj["id"], net.project_store(proj["id"])
    shared = [f["vram"] for f in functions]
    wanted = {f["name"] for f in functions if "c" not in f and f["status"] == "open" and shared.count(f["vram"]) == 1
              and kit.guessable(f["code"])}
    rows = {r["id"]: r for r in store.all(f"SELECT * FROM functions WHERE project_id=? AND {IN_BUILD}", pid) if r["name"] in wanted}
    units = net._unit_contexts(pid)
    headers = net._contexts(pid, {*units, ""})
    saved: dict[int, list[str]] = {i: [r["best_source"]] if r["best_source"] else [] for i, r in rows.items()}
    for a in store.all("SELECT a.function_id AS function, a.source FROM attempts a JOIN functions f ON f.id=a.function_id "
                       "WHERE f.project_id=? AND f.status='open' AND a.compiled=1 AND a.source IS NOT NULL ORDER BY a.score, a.id DESC", pid):
        if a["function"] in saved and len(saved[a["function"]]) < TRIES and a["source"] not in saved[a["function"]]:
            saved[a["function"]].append(a["source"])
    for i, row in rows.items():
        if (seed := row["seed"]) and seed not in saved[i]:  # (strict drafting keeps none that couldn't be read)
            saved[i].append(seed)
    out = {}
    for i, sources in saved.items():
        row = rows[i]
        header = headers.get(net._effective_unit(row, units))
        text = header["header"] if header else ""
        texts = [canonical_source(row, s) for s in sources]
        if texts:
            out[row["name"]] = [(f"{text}\n{s}\n", hashlib.sha256(f"{PROOF_KEY}\0{text}\0{s}".encode()).hexdigest()[:24], s) for s in texts]
    return out


def _proofs(net, slug: str, proj, kit, attempts: dict, log) -> tuple[dict[str, str], str]:
    """({digest: verdict}, why some couldn't be compared): each function's best saved attempt compared with the original, and the
    next one when it behaves differently. Verdicts are kept beside the build until the C or its header changes."""
    path = kit.folder(Path(proj["root"])) / "proof.json"
    try:
        known = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    console = net.console(proj)
    if console.behaviour is None or "behaviour" not in console.emulator_checks:
        return known, f"{console.name} has no behaviour check"
    for _ in range(ROUNDS):
        todo = {}
        for name, choices in attempts.items():
            best = next((c for c in choices if known.get(c[1]) != "differs"), None)
            if best and best[1] not in known:
                todo[name] = best
        if not todo:
            break
        try:
            found = behaviour.attempts(net, slug, {n: c[2] for n, c in todo.items()}, kit.PROOF_FRAMES, kit.TRIAL_INPUT,
                                       kit.folder(Path(proj["root"])) / "proof-calls", log=log)
        except NetworkError as error:
            if str(error) == "Stopped.":
                raise
            return known, str(error)
        known.update({c[1]: found.get(n, "error") for n, c in todo.items()})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(known, indent=1), encoding="utf-8")
    return known, ""


def _choose(functions: list[dict], attempts: dict, known: dict[str, str]) -> None:
    """Give each function its attempts to try: what behaved the same first, never what behaved differently."""
    for f in functions:
        choices = attempts.get(f["name"])
        if not choices:
            continue
        right = sorted((c for c in choices if known.get(c[1]) != "differs"), key=lambda c: known.get(c[1]) != "same")
        if right:
            f["attempts"] = [{"c": c[0], "proven": known.get(c[1]) == "same"} for c in right]
        else:
            f["wrong"] = True


def _project(net, proj, kit):
    """Everything the port is made from: every function, with its C where it's matched, and the C written for the port."""
    inputs = _inputs(net, proj, net.console(proj))
    root, image = Path(proj["root"]), inputs["image"]
    in_c = {f["name"]: f for f in inputs["functions"]}
    functions = []
    for row in inputs["rows"]:
        at, size = row["rom_offset"], row["size"] or len(row["target"] or b"")
        if in_c.get(row["name"], {}).get("copy"):  # overlays the matched build tells apart; this port can't yet
            in_c[row["name"]]["why"] = "another function is loaded at the same address"
        functions.append({"name": row["name"], "vram": row["vram"], "size": size, "thumb": bool(inputs["thumb"](row["vram"])),
                          "code": image[at:at + size] if at is not None else bytes(row["target"] or b""), "status": row["status"],
                          **{k: v for k, v in in_c.get(row["name"], {}).items() if k in ("c", "why")}})
    extra = {p.name: f"{inputs['header']}\n{p.read_text(encoding='utf-8')}\n" for p in sorted((root / kit.OWN_C).glob("*.c"))}
    symbols = net.symbols(proj["id"])
    return kit.Project(functions, extra, kit.resolver(symbols.resolve), symbols.next_after, image)


def _build(net, slug: str, log, stop, window: bool, tried: bool = True) -> dict:
    with net.progress.view():
        proj = net.project_row(slug, sync=False)
        kit = _kit(net, proj)
        project = _project(net, proj, kit)
    _draft_missing(net, proj, kit, project.functions, log, stop)
    with net.progress.view():
        attempts = _attempts(net, proj, kit, project.functions)
    unproven = ""
    if attempts:
        known, unproven = _proofs(net, slug, proj, kit, attempts, log)
        _choose(project.functions, attempts, known)
        if unproven:
            log(f"Some saved C couldn't be compared with the original: {unproven}")
    progress = getattr(log, "progress", lambda value: None)

    def step(phase, done=None, total=None):
        progress({"phase": phase, "slug": slug, **({"done": done, "total": total} if total else {})})
        if not done:
            log(phase)

    try:
        result = kit.build(project, kit.folder(Path(proj["root"])), window=window, log=log, stop=stop, step=step, tried=tried)
    except (kit.BuildError, toolchains.ToolchainError) as error:
        raise NetworkError(str(error)) from None
    return result


def _turn(net, slug: str, log):
    proj = net.project_row(slug, sync=False)
    cancel = getattr(log, "cancel_event", None) or threading.Event()
    folder = _kit(net, proj).folder(Path(proj["root"]))
    return folder, cancel, build_turn(folder, log, cancel.is_set, resource="native port", slug=slug)


def _missing(link: dict) -> str:
    return "; ".join(f"{g['symbols']:,} {g['about']}" for g in link["groups"]) or link["missing"][0]["why"]


def _running(link: dict) -> str:
    """Which C the program runs, in a sentence."""
    c = link.get("c")
    if not c:
        return ""
    said = f"It runs {c['matched']:,} functions from matched C, {c['proven']:,} from C that doesn't match but behaved as the original did " \
           f"on its first calls, and {c['unproven']:,} from C that doesn't match and isn't proven."
    if c.get("translated"):
        said += f" {c['translated']:,} written in assembly run as C made from their instructions."
    if c.get("written"):
        said += f" {c['written']:,} run from C written for the port."
    if c["wrong"]:
        said += f" {c['wrong']:,} with saved C that behaved differently are left out."
    if link.get("stand_ins"):
        said += f" {len(link['stand_ins']):,} library functions have the port's stand-ins (no sound)."
    return said


def _reached(trial: dict | None) -> str:
    if not trial:
        return ""
    if trial["stops"]:
        first = trial["stops"][0]
        return f"Run here with no window, it got to frame {first['frame']:,} and stopped at {first['name']}, called by {first['caller']}."
    if trial["crash"]:
        return f"Run here with no window, it crashed in {trial['crash']} at frame {trial['frames']:,}."
    ended = trial["ended"]
    return f"Run here with no window, {'' if ended.startswith(('the game ', 'it ')) else 'it '}{ended}."


def check(net, slug: str, log=print) -> dict:
    """Compile all of the C for this computer and list what is missing; link the game when nothing is."""
    _, cancel, turn = _turn(net, slug, log)
    with turn:
        kit = _kit(net, net.project_row(slug, sync=False))
        result = _build(net, slug, log, cancel.is_set, window=kit.refusal() is None)
    pc, link = result["pc"], result["link"]
    message = f"{pc['ok']:,} of {pc['total']:,} matched functions compile for 64-bit. "
    if not link["undefined"]:
        message += "Everything the game reaches is there" + (": it can be played." if result["linked"] else f". {kit.refusal()}")
    elif result["linked"]:
        message += f"It plays as far as it goes, and stops at the first of what's missing: {_missing(link)}."
    else:
        message += f"It can't link yet: {_missing(link)}."
    message = " ".join(x for x in (message, _running(link), _reached(result.get("trial"))) if x)
    log(message)
    return {"message": message, "ok": pc["ok"], "failed": pc["failed"], "undefined": link["undefined"], "linked": result["linked"]}


def play(net, slug: str, log=print) -> dict:
    """Build what changed, then open the game in its own window. Stop, and one game per project, are Play's (port/wasm/play.py)."""
    from ..port.wasm import play as games

    proj = net.project_row(slug, sync=False)
    kit, root = _kit(net, proj), Path(proj["root"])
    if why := kit.refusal():
        raise NetworkError(why)
    folder, cancel, turn = _turn(net, slug, log)
    with turn:
        result = _build(net, slug, log, cancel.is_set, window=True, tried=False)
        if not result["linked"]:
            raise NetworkError(f"The game can't be linked for this computer yet: {_missing(result['link'])}. Compile for PC lists each.")
        rom = root / net.cfg(proj)["rom"]["file"]
        log("Starting the game")
        output = folder / "play.log"
        with open(output, "wb") as sink:
            proc = subprocess.Popen(kit.play_command(folder, rom), cwd=folder, stdout=sink, stderr=subprocess.STDOUT, env=dict(os.environ))
        try:
            _wait_until_playing(proc, output, log, cancel)
        except BaseException:
            if proc.poll() is None:
                games.end(proc)
            raise
        games.adopt(slug, proc)
    log(f"Playing. The game's save is {kit.save(folder, rom)}")
    link = result["link"]
    message = "The game opened in its own window, running as a program of this computer. Closing it stops the game."
    if link["undefined"]:
        message += " It isn't all there: it plays until it needs something that is missing, then stops, and Port readiness says where."
    return {"native": True, "message": " ".join(x for x in (message, _running(link)) if x)}


def check_pictures(net, slug: str, inputs: str, frames: int, log=print) -> dict:
    """Build what changed, then compare the program's pictures with the console's emulator's (consoles/.../pictures.py)."""
    proj = net.project_row(slug, sync=False)
    kit, console, root = _kit(net, proj), net.console(proj), Path(proj["root"])
    folder, cancel, turn = _turn(net, slug, log)
    with turn:
        result = _build(net, slug, log, cancel.is_set, window=False, tried=False)
        if not result["linked"]:
            raise NetworkError(f"The game can't be linked for this computer yet: {_missing(result['link'])}. Compile for PC lists each.")
        try:
            report = kit.pictures.check(folder, root / net.cfg(proj)["rom"]["file"], inputs, frames=frames,
                                        reference=console.emulator, log=log, stop=cancel.is_set)
        except (kit.BuildError, console.emulator.EmulatorError) as error:
            raise NetworkError(str(error)) from None
    log(report["sentence"])
    return report


def export(net, slug: str, log=print) -> dict:
    """Build what changed and pack the program as a Mac app in build/gba-export/native (replaced)."""
    proj = net.project_row(slug, sync=False)
    kit, root, cfg = _kit(net, proj), Path(proj["root"]), net.cfg(proj)
    if why := kit.refusal():
        raise NetworkError(why)
    folder, cancel, turn = _turn(net, slug, log)
    with turn:
        result = _build(net, slug, log, cancel.is_set, window=True, tried=False)
        if not result["linked"]:
            raise NetworkError(f"The game can't be linked for this computer yet: {_missing(result['link'])}. Compile for PC lists each.")
        log("Packing the app")
        image = (root / cfg["rom"]["file"]).read_bytes()
        dest = kit.export.folder(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        (dest.parent / ".gitignore").write_text("*\n", encoding="utf-8")  # built from the game: never committed
        try:
            app = kit.export.package(dest, folder, title=cfg["rom"].get("title") or slug, sha1=hashlib.sha1(image).hexdigest(),
                                     image=image, sdl=toolchains.ensure("sdl3", log=log), machine=platform.machine())
        except (kit.BuildError, toolchains.ToolchainError) as error:
            raise NetworkError(str(error)) from None
    message = f"Made {app}. Open it to play: it asks for your ROM the first time. Keep it to yourself: part of it is made from the game's code."
    log(message)
    return {"path": str(app), "message": message}


def summary(net, proj) -> dict | None:
    """The last check's report for Port readiness (it never builds): None before the first. `stopped`: where the game last
    played stopped, from what it printed."""
    kit = net.console(proj).native_port
    if kit is None or not net.is_rom(proj):
        return None
    saved = kit.load(Path(proj["root"]))
    if saved:
        try:
            said = (kit.folder(Path(proj["root"])) / "play.log").read_text(encoding="utf-8", errors="replace")
        except OSError:
            said = ""
        saved["link"]["stopped"] = next((line[6:] for line in reversed(said.splitlines()) if line.startswith("error ")), "")
        saved["link"]["linked"] = saved.get("linked", False)
        saved["link"]["trial"] = saved.get("trial")
        saved["link"]["pictures"] = kit.pictures.load(kit.folder(Path(proj["root"])))
    return saved
