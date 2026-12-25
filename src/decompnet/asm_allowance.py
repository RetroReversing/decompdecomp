"""Where the user allows a little inline assembly (inline_asm.py says how little, and what never is).

Off for everything until the user turns it on, for one function (its page) or a whole project (its Settings). The
choice is kept in this computer's catalog, by project and function id, and nowhere else: not in the project's
settings, its database, its saved folder or what a room sends. So a restored save, a room's host, another game's C or
an agent (which has no tool for it) can bring C with assembly here, but never the permission to compile it.

The switch alone isn't enough for an agent: assembly is the last resort, so a function also needs evidence the app
accepted (asm_evidence.py), and only the instructions it covers may be assembly. A match that has some is an "Inline
asm" function, never one matched in C (asm_type.py).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar

from . import asm_evidence, inline_asm
from .project import settings

KEY = "inline-asm:"
OFF = {"project": False, "functions": []}


def read(net, project_id: int) -> dict:
    """{"project": allowed everywhere, "functions": [ids allowed one by one]}"""
    row = net.store.one("SELECT value FROM settings WHERE key=?", f"{KEY}{int(project_id)}")
    if row is None:
        return OFF
    try:
        saved = json.loads(row["value"])
        return {"project": saved.get("project") is True,
                "functions": [int(i) for i in saved.get("functions") or []]}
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


# Who submits, for `limit`: "" an agent (evidence needed), YOU the user in the C editor, SAVED a match that is judged
# again from the user's own saved work, CLI a command-line agent that judges as "you" through the app's API (evidence
# needed, like any agent). Set around the submission in this thread, never read from the C.
YOU, SAVED, CLI = "you", "saved", "cli"
_submitter: ContextVar[str] = ContextVar("asm_submitter", default="")


@contextmanager
def submitted_by(who: str):
    token = _submitter.set(who)
    try:
        yield
    finally:
        _submitter.reset(token)


def held(net, proj) -> list[int]:
    """The functions that wait for the user to allow the inline assembly their evidence shows they need: nobody is
    handed one, and one asked for by name still comes (plain C that matches is better)."""
    rows = net.project_store(proj["id"]).all(
        f"SELECT id,meta,target FROM functions WHERE project_id=? AND status='open' AND {asm_evidence.WAITING}", proj["id"])
    if not rows:
        return []
    state = read(net, proj["id"])
    return [r["id"] for r in rows if not state["project"] and r["id"] not in state["functions"] and asm_evidence.saved(r)]


def by_agent(agent) -> str:
    """Who a submission of `agent` is from, for submitted_by (a saved match judged again keeps saying so)."""
    return YOU if agent is not None and agent.name == "you" and _submitter.get() != CLI else _submitter.get()


def limit(net, proj, fn) -> inline_asm.Allowance:
    """How much inline assembly `fn`'s C may have now, and which: every compile and every match recorded asks here.

    0 (with `why`) unless the user's switch is on for it. Then what an agent's accepted evidence covers
    (asm_evidence.py), what the source it matched with already says, or, for the user's own C, any few instructions. A
    function matched in plain C has none, whoever asks."""
    try:
        if not allowed(net, proj, fn):
            return _none("")
        most = inline_asm.limit(fn["n_insns"])
        matched = fn["status"] == "matched"
        if matched and (fn["inline_asm"] or 0) <= 0 and not amount(net, proj, fn, fn["matched_source"]):
            return _none(f"{fn['name']} is matched in plain C, which inline assembly never replaces")
        if _submitter.get() in (YOU, SAVED):
            return inline_asm.Allowance(most)
        if matched and (own := _own_statements(net, proj, fn)):
            return _covering(net, proj, fn, own, most, "the source it matched with")
        if evidence := asm_evidence.saved(fn):
            return _covering(net, proj, fn, asm_evidence.pieces(evidence), most, "the function's evidence")
        return _none("the user allows a little here, but only once the app has accepted evidence that this function needs "
                     "it: write it in plain C, and when only instructions the compiler can't print are left, call "
                     "needs_inline_asm")
    except (KeyError, IndexError, sqlite3.Error):  # (a row without them, a catalog that can't be read: off)
        return _none("")


def _none(why: str) -> inline_asm.Allowance:
    out = inline_asm.Allowance(0)
    out.why = why
    return out


def _covering(net, proj, fn, pieces, most: int, what: str) -> inline_asm.Allowance:
    return inline_asm.Allowance(most, asm_evidence.Covered(_arch(net, proj, fn), pieces, what))


def _arch(net, proj, fn) -> str:
    from .network import NetworkError
    try:
        return asm_evidence.target_code(net, proj, fn).arch
    except (NetworkError, ValueError, TypeError, AttributeError):  # (no target to read: the project's processor)
        return proj["arch"]


def _own_statements(net, proj, fn) -> list[tuple[str, ...]]:
    if not fn["matched_source"]:
        return []
    try:
        return inline_asm.statements(_read_as(proj, fn["matched_source"]), context(net, proj, fn))
    except inline_asm.AsmRefused:
        return []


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


def context(net, proj, fn) -> "str | inline_asm.Header":
    """What is compiled before `fn`'s C: its shared header, or for a project-mode game what its header files bring."""
    if settings(proj["config"]).get("kind") == "fork":
        from .app.forkengine import header_assembly
        return header_assembly(proj["root"])
    row = net._context(proj["id"], fn["unit"])
    return row["header"] or "" if row is not None else ""


def _read_as(proj, source: str) -> str:
    """`source` as its project's own check reads it: a project-mode game may give variables asm names."""
    if settings(proj["config"]).get("kind") != "fork":
        return source
    from .app.forkengine import without_asm_names
    return without_asm_names(source)


def amount(net, proj, fn, source: str | None) -> int:
    """The instructions of inline assembly in C (0: plain C), whether or not they are allowed."""
    return inline_asm.amount(_read_as(proj, source), context(net, proj, fn)) if source else 0


def matches(net, proj) -> dict[int, int]:
    """{function id: instructions} of the "Inline asm" functions (asm_type.py)."""
    return {r["id"]: r["inline_asm"] for r in net.project_store(proj["id"]).all(
        "SELECT id,inline_asm FROM functions WHERE project_id=? AND inline_asm>0 AND status='matched'", proj["id"])}


def summary(net, proj) -> dict:
    """What the project's page shows: whether it is on, for how many functions, and how many matches use it."""
    state, waits = read(net, proj["id"]), asm_evidence.any_waiting(net, proj)
    used = net.project_store(proj["id"]).one("SELECT COUNT(*) AS n FROM functions WHERE project_id=? AND inline_asm>0", proj["id"])["n"]
    return {"project": state["project"], "functions": len(state["functions"]), "matched": used,
            "waiting": len(asm_evidence.waiting(net, proj)) if waits else 0, "held": len(held(net, proj)) if waits else 0}


def report(net, proj) -> dict:
    """`summary`, with each function it is on for, whose match uses it, or that waits with accepted evidence."""
    state, used = read(net, proj["id"]), matches(net, proj)
    waits = {w["id"]: w for w in asm_evidence.waiting(net, proj)}
    rows = net.project_store(proj["id"]).all(
        "SELECT id,name,status,n_insns,best_score FROM functions WHERE project_id=? AND id IN "
        "(SELECT value FROM json_each(?)) ORDER BY name", proj["id"], json.dumps(sorted({*state["functions"], *used, *waits})))
    return {"project": state["project"], "functions": len(state["functions"]), "matched": len(used), "waiting": len(waits),
            "held": len(held(net, proj)),
            "max_statement": inline_asm.MAX_STATEMENT, "max_function": inline_asm.MAX_FUNCTION,
            "rows": [{"name": r["name"], "status": r["status"], "insns": r["n_insns"], "best": r["best_score"],
                      "allowed": r["id"] in state["functions"], "asm": used.get(r["id"], 0),
                      "needs": waits[r["id"]]["asm"] if r["id"] in waits else 0,
                      "by": waits[r["id"]]["agent"] if r["id"] in waits else ""} for r in rows]}


def detail(net, proj, fn, source: str | None) -> dict:
    """For a function's page: who allowed it ("function", "project", ""), how much, and how much its C uses."""
    return {"allowed": allowed(net, proj, fn), "limit": inline_asm.limit(fn["n_insns"]),
            "used": amount(net, proj, fn, source), "matched": fn["status"] == "matched",
            "evidence": asm_evidence.view(fn)}


def brief(net, proj, fn) -> list[str]:
    """What an agent reads about assembly in this function's brief: nothing for most of them."""
    if fn["status"] == "matched":
        return [f"INLINE ASM TYPE: this match has {fn['inline_asm']} instructions of inline assembly, so it isn't counted as "
                "matched in C. The same bytes from plain C are an improvement: submit them with compile_and_diff, no "
                "claim needed."] if (fn["inline_asm"] or 0) > 0 else []
    evidence, on = asm_evidence.saved(fn), allowed(net, proj, fn)
    if evidence is None:
        return ["INLINE ASM: a last resort the user allows here, for the few instructions this compiler can't print from any "
                "C. Match everything else in plain C first; then needs_inline_asm with each instruction's address and why "
                "(the app checks it). Until that is accepted C with asm is refused."] if on else []
    said = "; ".join(f"`{' / '.join(run)}`" for run in asm_evidence.pieces(evidence))
    if not on:
        return [f"NEEDS INLINE ASM: {evidence.get('agent')} showed that {evidence['insns']} instructions can't come from C here "
                f"({said}). Only the user can allow assembly for it. Plain C that matches is still welcome."]
    return [f"INLINE ASM: allowed for exactly these instructions: {said}. Write each as a statement such as "
            f'asm("mov r3, r3\\n\\tnop"), at most {inline_asm.MAX_STATEMENT} instructions in one, and everything else in '
            "plain C; assembly anywhere else is refused, and so are directives, data, labels, asm functions and register "
            "variables. The match is filed as \"Inline asm\", not as matched in C."]


def refusal(net, proj, fn, source: str | None) -> str | None:
    """Why C that wasn't compiled here (a room's match, a member's report) can't be kept for `fn`, or None."""
    if not source:
        return None
    header = context(net, proj, fn)
    if not inline_asm.present(source, header):
        return None
    most = limit(net, proj, fn)
    if not most:
        return "it has inline assembly" + (f", and {most.why}" if most.why else ", which isn't allowed for this function here")
    try:
        inline_asm.check(source, most, header)
    except inline_asm.AsmRefused as error:
        return str(error)
    return None
