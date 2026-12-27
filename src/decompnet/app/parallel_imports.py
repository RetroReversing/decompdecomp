"""Several imports at once: what keeps two of them apart, and the ROM library's batch that runs them.

An import takes minutes (a 16 MiB Game Boy Advance game half an hour on a busy computer), most of it in a
disassembler of its own, so a batch that did one game after another kept the rest waiting for no reason.

Two imports must not take the same project folder or make two projects of the same game. Both used to be a look at
the database and the disk, true only while nothing else imports: `claim` holds a game while it is imported (another
copy of it waits, then finds the project made), and `free_slug` keeps the name it gave until that import ends.
"""

from __future__ import annotations

import contextvars
import threading
import time
from contextlib import contextmanager

AT_ONCE = 2  # each uses a core and often over a gigabyte of memory, beside the agents at work
AT_ONCE_LIMIT = 8
POLL_SECONDS = 0.25  # how often a batch looks for Stop and a changed limit

_changed = threading.Condition()
_games: set[tuple[str, str]] = set()  # (home, SHA-1) being imported
_slugs: dict[tuple[str, str], object] = {}  # (home, slug) given to an import that hasn't ended -> its claim
_claim: contextvars.ContextVar = contextvars.ContextVar("import_claim", default=None)


def at_once(value) -> int:
    """The setting's value as a count: 1 to AT_ONCE_LIMIT, AT_ONCE when it is missing or not a number."""
    try:
        return max(1, min(AT_ONCE_LIMIT, int(value)))
    except (TypeError, ValueError):
        return AT_ONCE


@contextmanager
def claim(net, sha1: str, log=print):
    """Hold the game with this SHA-1 while it is imported. Another import of it waits here, and can be stopped."""
    game, token = (str(net.workspace), sha1), object()
    check_cancel = getattr(log, "check_cancel", lambda: None)
    told = False
    while True:
        with _changed:
            if game not in _games:
                _games.add(game)
                break
            if told:
                _changed.wait(POLL_SECONDS)
        if not told:
            log("Another copy of this game is being imported: waiting for it to finish.")
            told = True
        check_cancel()
    before = _claim.set(token)
    try:
        yield
    finally:
        _claim.reset(before)
        with _changed:
            _games.discard(game)
            for key in [key for key, owner in _slugs.items() if owner is token]:
                del _slugs[key]
            _changed.notify_all()


def free_slug(net, base: str) -> str:
    """`base`, or `base-2`, ...: a name no project, folder or running import has. Inside a `claim` it stays taken
    until that ends, since the project's folder and row come later."""
    home, token = str(net.workspace), _claim.get()
    with _changed:
        slug, n = base, 2
        while ((home, slug) in _slugs or net.store.one("SELECT 1 FROM projects WHERE slug=?", slug)
               or (net.workspace / slug).exists()):
            slug, n = f"{base}-{n}", n + 1
        if token is not None:
            _slugs[home, slug] = token
        return slug


def run_batch(names: list[str], work, limit, log) -> list:
    """`work(i, log)` for each name, in order, `limit()` at a time (asked again as it runs, so a changed setting
    applies to the batch under way). Returns the results in the order of `names`.

    Each gets a log of its own: its lines carry its name, and the step it reports shows beside the game in the
    batch's progress ({"games": [{name, step, started}]}) instead of replacing the batch's count. Stop starts no
    more games, waits for those running to stop, and then ends the job."""
    from ..read_cache import JOB_ATTEMPTS, patient
    from . import maintenance

    results: list = [None] * len(names)
    errors: list[BaseException] = []
    running: dict[int, dict] = {}
    changed = threading.Condition()
    done = 0
    user_waits = threading.Event()
    user_waits.set()

    def report() -> None:  # (caller holds `changed`)
        games = [dict(running[i]) for i in sorted(running)]
        phase = "Importing " + ", ".join(g["name"] for g in games) if games else "Importing"
        log.progress({"phase": phase, "done": done, "total": len(names), "games": games})

    def game_log(i: int):
        def line(text: str) -> None:
            log(f"{names[i]}: {text}" if len(names) > 1 else str(text))
            step(str(text))

        def step(text: str) -> None:
            with changed:
                if i in running:
                    running[i]["step"] = text.strip().splitlines()[0][:200] if text.strip() else ""
                    report()

        def progress(value: dict) -> None:
            log.check_cancel()
            total, finished = value.get("total"), value.get("finished", value.get("done"))
            step(str(value.get("phase") or "") + (f" ({finished:,} / {total:,})" if total and finished is not None else ""))

        line.progress, line.check_cancel, line.cancel_event = progress, log.check_cancel, log.cancel_event
        return line

    def run(i: int) -> None:
        nonlocal done
        try:
            # what the job's own thread has (support.Jobs): the user waits for this, and reads of busy metadata wait
            with maintenance.foreground(user_waits), patient(attempts=JOB_ATTEMPTS, check_cancel=log.check_cancel):
                results[i] = work(i, game_log(i))
        except BaseException as e:  # noqa: BLE001 - raised again by the batch, once the other games have ended
            errors.append(e)
        finally:
            with changed:
                running.pop(i, None)
                done += 1
                changed.notify_all()

    following = 0
    with changed:
        while running or (following < len(names) and not errors and not log.cancel_event.is_set()):
            while (following < len(names) and len(running) < limit() and not errors
                   and not log.cancel_event.is_set()):
                running[following] = {"name": names[following], "step": "", "started": time.time()}
                threading.Thread(target=contextvars.copy_context().run, args=(run, following), daemon=True,
                                 name=f"import-{following}").start()
                following += 1
            try:
                report()
            except RuntimeError:  # Stop: the games running have to end before the job does
                if not log.cancel_event.is_set():
                    raise
            changed.wait(POLL_SECONDS)
    log.check_cancel()
    if errors:
        raise errors[0]
    return results
