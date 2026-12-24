"""Where the user allows a little inline assembly (inline_asm.py says how little, and what never is).

Off for everything until the user turns it on, for one function (its page) or a whole project (its Settings). The
choice is kept in this computer's catalog, by project and function id, and nowhere else: not in the project's
settings, its database, its saved folder or what a room sends. So a restored save, a room's host, another game's C or
an agent (which has no tool for it) can bring C with assembly here, but never the permission to compile it.
"""

from __future__ import annotations

import json
import sqlite3

from . import inline_asm
from .project import settings

KEY = "inline-asm:"
OFF = {"project": False, "functions": [], "seen": []}


def read(net, project_id: int) -> dict:
    """{"project": allowed everywhere, "functions": [ids allowed one by one], "seen": [ids whose C had some]}"""
    row = net.store.one("SELECT value FROM settings WHERE key=?", f"{KEY}{int(project_id)}")
    if row is None:
        return OFF
    try:
        saved = json.loads(row["value"])
        return {"project": saved.get("project") is True,
                **{k: [int(i) for i in saved.get(k) or []] for k in ("functions", "seen")}}
    except (AttributeError, TypeError, ValueError):
        return OFF  # (unreadable is off)


def _change(net, project_id: int, change) -> dict:
    with net.store.tx() as db:
        row = db.execute("SELECT value FROM settings WHERE key=?", (f"{KEY}{int(project_id)}",)).fetchone()
        state = {**{k: (list(v) if isinstance(v, list) else v) for k, v in OFF.items()},
                 **(json.loads(row["value"]) if row else {})}
        change(state)
        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (f"{KEY}{int(project_id)}", json.dumps(state)))
    return state


def forget(net, project_id: int) -> None:
    with net.store.tx() as db:
        db.execute("DELETE FROM settings WHERE key=?", (f"{KEY}{int(project_id)}",))


def allowed(net, proj, fn) -> str:
    """"function" or "project" (what the user turned on for `fn`), or ""."""
    if fn is None:
        return ""
    state = read(net, proj["id"])
    return "function" if fn["id"] in state["functions"] else "project" if state["project"] else ""


def limit(net, proj, fn) -> int:
    """How many instructions of inline assembly `fn`'s C may have: 0 unless the user allowed some."""
    try:
        return inline_asm.limit(fn["n_insns"]) if allowed(net, proj, fn) else 0
    except (KeyError, IndexError, sqlite3.Error):  # (a row without them, a catalog that can't be read: off)
        return 0


def set_allowed(net, slug: str, on: bool, function: str | None = None) -> dict:
    """The user's switch, for one function or (without one) the whole project. Only the app's own page calls it."""
    proj = net.project_row(slug) if hasattr(net, "project_row") else net._project(slug)
    fn = net._function(function, slug) if function else None

    def change(state):
        if fn is None:
            state["project"] = on
        else:
            state["functions"] = sorted((set(state["functions"]) - {fn["id"]}) | ({fn["id"]} if on else set()))
    _change(net, proj["id"], change)
    net.bump_generation(proj["id"])  # a refusal of the same C is no longer its answer
    if on and (link := getattr(net, "links", {}).get(slug)) is not None:
        link.resync = True  # what the room sent and wasn't kept here comes again
    with net.project_store(proj["id"]).tx() as db:
        net._event(db, proj["id"], None, "inline_asm",
                   f"{fn['name'] if fn is not None else 'the whole project'}: you {'allowed' if on else 'stopped allowing'} "
                   "a little inline assembly")
    return report(net, proj)


def note(net, proj, fn, source: str) -> None:
    """Remember that C with assembly was judged for `fn`, so its match can be marked without reading every match."""
    if fn["id"] not in (state := read(net, proj["id"]))["seen"] and (state["project"] or state["functions"]) \
            and has(net, proj, fn, source):
        _change(net, proj["id"], lambda s: s.update(seen=sorted({*s["seen"], fn["id"]})))


def _header(net, proj, fn) -> str:
    row = net._context(proj["id"], fn["unit"])  # (a project-mode game's headers are its files: none here)
    return row["header"] or "" if row is not None else ""


def _read_as(proj, source: str) -> str:
    """`source` as its project's own check reads it: a project-mode game may give variables asm names."""
    if settings(proj["config"]).get("kind") != "fork":
        return source
    from .app.forkengine import without_asm_names
    return without_asm_names(source)


def has(net, proj, fn, source: str | None) -> bool:
    return bool(source) and inline_asm.present(_read_as(proj, source), _header(net, proj, fn))


def count(net, proj, fn, source: str | None) -> int:
    """The instructions of inline assembly in C the judge accepted (0: none)."""
    if not has(net, proj, fn, source):
        return 0
    try:
        return inline_asm.check(_read_as(proj, source), inline_asm.MAX_FUNCTION, _header(net, proj, fn))[0]
    except inline_asm.AsmRefused:
        return 0


def matches(net, proj) -> dict[int, int]:
    """{function id: instructions} of the matched functions whose C uses it. Empty, at no cost, where it never was on."""
    state = read(net, proj["id"])
    if state is OFF or not state["seen"]:
        return {}
    rows = net.project_store(proj["id"]).all(
        "SELECT id,unit,matched_source FROM functions WHERE project_id=? AND status='matched' "
        "AND id IN (SELECT value FROM json_each(?))", proj["id"], json.dumps(state["seen"]))
    return {r["id"]: n for r in rows if (n := count(net, proj, r, r["matched_source"]))}


def summary(net, proj) -> dict:
    """What the project's page shows: whether it is on, for how many functions, and how many matches use it."""
    state = read(net, proj["id"])
    return {"project": state["project"], "functions": len(state["functions"]), "matched": len(matches(net, proj))}


def report(net, proj) -> dict:
    """`summary`, with each function it is on for or whose match uses it."""
    state, used = read(net, proj["id"]), matches(net, proj)
    rows = net.project_store(proj["id"]).all(
        "SELECT id,name,status,n_insns,best_score FROM functions WHERE project_id=? AND id IN "
        "(SELECT value FROM json_each(?)) ORDER BY name", proj["id"], json.dumps(sorted({*state["functions"], *used})))
    return {"project": state["project"], "functions": len(state["functions"]), "matched": len(used),
            "max_statement": inline_asm.MAX_STATEMENT, "max_function": inline_asm.MAX_FUNCTION,
            "rows": [{"name": r["name"], "status": r["status"], "insns": r["n_insns"], "best": r["best_score"],
                      "allowed": r["id"] in state["functions"], "asm": used.get(r["id"], 0)} for r in rows]}


def detail(net, proj, fn, source: str | None) -> dict:
    """For a function's page: who allowed it ("function", "project", ""), how much, and how much its C uses."""
    return {"allowed": allowed(net, proj, fn), "limit": inline_asm.limit(fn["n_insns"]),
            "used": count(net, proj, fn, source) if source and read(net, proj["id"]) is not OFF else 0}


def brief(net, proj, fn) -> list[str]:
    """The line an agent reads about a function the user allowed it for."""
    most = limit(net, proj, fn)
    if not most:
        return []
    return [f"INLINE ASM: the user allows a little here, after C: write everything in C first, and only for the few "
            f"instructions no C can make this compiler print (a delay of nops, a push/pop around one call) use a "
            f'statement such as asm("mov r3, r3\\n\\tnop"); at most {inline_asm.MAX_STATEMENT} instructions in a '
            f"statement and {most} in the function. Instructions only: no directives, data, labels, asm functions or "
            f"register variables. The match is marked as using it."]


def refusal(net, proj, fn, source: str | None) -> str | None:
    """Why C that wasn't compiled here (a room's match, a member's report) can't be kept for `fn`, or None."""
    if not source:
        return None
    header, most = _header(net, proj, fn), limit(net, proj, fn)
    if not inline_asm.present(source, header):
        return None
    if not most:
        return "it has inline assembly, which isn't allowed for this function here"
    try:
        inline_asm.check(source, most, header)
    except inline_asm.AsmRefused as error:
        return str(error)
    return None
