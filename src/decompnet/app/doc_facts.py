"""Facts about the game that agents propose while they work, each saying what it rests on (the Docs tab).

A matching helper reads a function closely, learns something a page would want ("the lap timer counts in 1/30 s"), and
moves on. `propose_doc` keeps that sentence with the code it cites and its basis:
- `matched`: the C of functions that match byte for byte. Checked here, never taken on the agent's word;
- `emulator`: seen while the game ran;
- `assembly`: read from the instructions;
- `guess`: it fits, nothing shows it.

The user keeps or dismisses a fact. Until then agents find it by searching, marked as not reviewed, and it stays out
of every brief: one model's guess must not read like something known (knowledge.py has the same rule).

Once kept, the writer (docs_writer.py) puts it on a page: `written` says it is on `page`, `aside` why it was left off.

A cite remembers the code as it was (written_docs.stamp). A fact whose code changed since is flagged, for the user or
for an agent, who checks it again with `propose_doc(fact=N, ...)`. The tables are made by the first fact.
"""

from __future__ import annotations

import difflib
import re
import time
import uuid

from ..network import NetworkError
from . import written_docs

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS doc_facts(
      id INTEGER PRIMARY KEY, uid TEXT NOT NULL, number INTEGER NOT NULL,
      project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      text TEXT NOT NULL, basis TEXT NOT NULL, evidence TEXT NOT NULL, page TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL, author TEXT NOT NULL DEFAULT '', created_at REAL NOT NULL, updated_at REAL NOT NULL,
      written INTEGER NOT NULL DEFAULT 0, aside TEXT NOT NULL DEFAULT '', UNIQUE(project_id, uid))""",
    """CREATE TABLE IF NOT EXISTS doc_fact_cites(
      fact_id INTEGER NOT NULL REFERENCES doc_facts(id) ON DELETE CASCADE, name TEXT NOT NULL,
      function_id INTEGER, address INTEGER, code TEXT, matched INTEGER, PRIMARY KEY(fact_id, name))""",
    "CREATE INDEX IF NOT EXISTS idx_doc_fact_cites_function ON doc_fact_cites(function_id)",
)
# `number` is what people and agents call a fact by, from 1 in each project: a project's row ids start in the billions,
# and an agent had to type one back. `uid` is the same fact on another computer.
NEXT = "(SELECT COALESCE(MAX(number),0)+1 FROM doc_facts WHERE project_id=?)"
PROPOSED, KEPT, DISMISSED = "proposed", "kept", "dismissed"
STATUSES = (PROPOSED, KEPT, DISMISSED)
# weakest first: a fact's basis is only ever raised, unless its code changed
BASES = {"guess": "Guess", "assembly": "Assembly", "emulator": "Seen running", "matched": "Matched C"}
MAX_TEXT = 500  # a fact is a sentence or two; more is a page
MAX_EVIDENCE = 400
SAME_FACT_RATIO = 0.9
BRIEF_FACTS = 3


def _ready(store) -> bool:
    return store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='doc_fact_cites'") is not None


def _prepare(store) -> None:
    has = {row["name"] for row in store.all("PRAGMA table_info(doc_facts)")}
    if "written" in has:
        return
    with store.tx() as db:
        for sql in SCHEMA:
            db.execute(sql)
        if has:  # made before facts were written up
            db.execute("ALTER TABLE doc_facts ADD COLUMN written INTEGER NOT NULL DEFAULT 0")
            db.execute("ALTER TABLE doc_facts ADD COLUMN aside TEXT NOT NULL DEFAULT ''")


def _rows(net, slug: str, where: str = "1", *args) -> list:
    proj = net.project_row(slug)
    store = net.project_store(proj["id"])
    if not _ready(store):
        return []
    return store.all(f"SELECT * FROM doc_facts WHERE project_id=? AND {where} ORDER BY id DESC", proj["id"], *args)


def _placed(row) -> dict:
    """Whether the fact is on its page, or why it was left off. Tables from before the writer say neither."""
    return {"written": bool(row["written"]), "aside": row["aside"]} if "written" in row.keys() else {"written": False, "aside": ""}


def _shown(net, row) -> dict:
    store = net.project_store(row["project_id"])
    cites = store.all("SELECT * FROM doc_fact_cites WHERE fact_id=?", row["id"])
    text, links = written_docs.current(store, row["project_id"], row["text"], cites)
    evidence, more = written_docs.current(store, row["project_id"], row["evidence"], cites)
    return {"id": row["number"], "text": text, "evidence": evidence, "cites": links | more, "basis": row["basis"],
            "basis_title": BASES[row["basis"]], "page": row["page"], "status": row["status"], "author": row["author"],
            "updated_at": row["updated_at"], "changed": written_docs.changes(store, row["project_id"], cites),
            "address": min((cite["address"] or 0 for cite in cites), default=0), **_placed(row)}


def listing(net, slug: str) -> list[dict]:
    """Facts for the Docs tab: what waits for the user first, then those whose code changed, then the rest."""
    facts = [_shown(net, row) for row in _rows(net, slug, "status<>?", DISMISSED)]
    return sorted(facts, key=lambda fact: (fact["status"] != PROPOSED, not fact["changed"]))


def count(net, slug: str) -> int:
    return len(_rows(net, slug, "status<>?", DISMISSED))


def waiting(net, slug: str) -> int:
    return len(_rows(net, slug, "status=?", PROPOSED))


def unwritten(net, slug: str) -> list[dict]:
    """The kept facts that wait for the writer, by page and then address: neighbouring code is often one system. One
    whose code changed waits for the user first."""
    facts = [_shown(net, row) for row in _rows(net, slug, "status=?", KEPT) if not any(_placed(row).values())]
    return sorted((fact for fact in facts if not fact["changed"]), key=lambda fact: (fact["page"], fact["address"], fact["id"]))


def of_page(net, slug: str, page: str) -> list[dict]:
    return [_shown(net, row) for row in _rows(net, slug, "status<>? AND page=?", DISMISSED, page)]


def citing(net, slug: str, function_id: int, status: str = "") -> list[dict]:
    """The facts that cite a function, the dismissed ones left out."""
    rows = _rows(net, slug, "status<>? AND (?='' OR status=?) AND id IN (SELECT fact_id FROM doc_fact_cites WHERE function_id=?)",
                 DISMISSED, status, status, function_id)
    return [_shown(net, row) for row in rows]


def line(fact: dict) -> str:
    """A fact as an agent reads it, with everything that says how far to trust it."""
    said = [fact["basis_title"].lower()]
    if fact["status"] == PROPOSED:
        said.append("not reviewed")
    if fact["changed"]:
        said.append("needs another look: " + "; ".join(fact["changed"]))
    return f"- fact {fact['id']} ({', '.join(said)}): {fact['text']}"


def search(net, slug: str, words: list[str], limit: int = 10) -> list[str]:
    found = [fact for fact in listing(net, slug)
             if words and all(word in f"{fact['text']} {fact['evidence']}".lower() for word in words)]
    return [line(fact) for fact in found[:limit]]


def as_text(net, slug: str, query: str = "") -> str:
    facts, words = listing(net, slug), query.lower().split()
    lines = [f"{line(fact)}\n  Shown by: {fact['evidence']}" for fact in facts
             if all(word in f"{fact['text']} {fact['evidence']}".lower() for word in words)]
    return "\n".join(["# Facts agents found", "", *(lines or ["None" + (" matching." if words else " yet.")])])


def brief(net, proj, fn) -> list[str]:
    """What the user kept about this function. Not proposals, and not what needs another look."""
    facts = [fact for fact in citing(net, proj["slug"], fn["id"], KEPT) if not fact["changed"]][:BRIEF_FACTS]
    return ["", "Known about this function:", *(f"- {fact['text']} ({fact['basis_title'].lower()})" for fact in facts)] if facts else []


# ---------------------------------------------------------------------------------------------- proposing

def _basis(store, basis: str, cites: dict) -> None:
    if basis not in BASES:
        raise NetworkError(f"There is no basis {basis!r}. Say what the fact rests on: {', '.join(reversed(BASES))}.")
    if basis != "matched":
        return
    functions = {name: cite for name, cite in cites.items() if cite["function_id"] is not None}
    if not functions:
        raise NetworkError('Not saved: basis="matched" needs a matched function to rest on. Cite one, or use assembly.')
    if unmatched := [name for name, cite in functions.items() if not cite["matched"]]:
        raise NetworkError(f"Not saved: {', '.join(unmatched[:5])} isn't matched, so its C proves nothing yet. Use "
                           "basis=\"assembly\" if the instructions show it, else \"guess\".")


def _write_cites(db, fact: int, cites: dict) -> None:
    db.execute("DELETE FROM doc_fact_cites WHERE fact_id=?", (fact,))
    db.executemany("INSERT INTO doc_fact_cites(fact_id,name,function_id,address,code,matched) VALUES(?,?,?,?,?,?)",
                   [(fact, name, c["function_id"], c["address"], c["code"], c["matched"]) for name, c in cites.items()])


def _cited(net, proj, text: str, evidence: str) -> dict:
    names = written_docs.links(f"{text}\n{evidence}")[0]
    cites = written_docs.resolve(net.project_store(proj["id"]), proj["id"], names)
    if unknown := [name for name in names if name not in cites]:
        raise NetworkError(f"Not saved: {', '.join(unknown[:5])} is no function or global of this project. Cite what "
                           "exists, by its current name.")
    if not cites:
        raise NetworkError("Not saved: cite the functions or globals that show it, like [[func_80012340]].")
    return cites


def _short(what: str, said: str, most: int) -> str:
    said = " ".join(str(said).split())
    if len(said) > most:
        raise NetworkError(f"Not saved: the {what} is {len(said)} characters, over {most}. Keep to one fact.")
    return said


def propose(net, agent, slug: str, text: str = "", basis: str = "", evidence: str = "", page: str = "", fact: int = 0) -> str:
    """The `propose_doc` tool: a new fact, or (`fact`) one checked again with what shows it now."""
    proj = net.project_row(slug)
    store = net.project_store(proj["id"])
    text, evidence = _short("fact", text, MAX_TEXT), _short("evidence", evidence, MAX_EVIDENCE)
    if not evidence:
        raise NetworkError("Not saved: say in evidence what shows it (the function and what it does there).")
    if fact:
        return _again(net, proj, store, agent, fact, basis, evidence)
    if not text:
        raise NetworkError("Say the fact in text: one or two sentences about how the game works.")
    cites = _cited(net, proj, text, evidence)
    _basis(store, basis, cites)
    if page and page not in {p["id"] for p in written_docs.listing(net, slug)}:
        raise NetworkError(f"Not saved: there is no written page {page!r}. Leave page out, or pick one docs() lists.")
    said = re.findall(r"\w+", text.lower())
    for row in _rows(net, slug):
        if difflib.SequenceMatcher(None, said, re.findall(r"\w+", _shown(net, row)["text"].lower())).ratio() < SAME_FACT_RATIO:
            continue
        if row["status"] == DISMISSED:
            raise NetworkError(f"Not saved: the user dismissed this as fact {row['number']}.")
        raise NetworkError(f"Fact {row['number']} says nearly the same: \"{row['text']}\". Stronger evidence for it? "
                           f"propose_doc(fact={row['number']}, basis=..., evidence=...). If yours differs, reword it to say how.")
    _prepare(store)
    now = time.time()
    with store.tx() as db:
        row = db.execute("INSERT INTO doc_facts(uid,project_id,text,basis,evidence,page,status,author,created_at,updated_at,number) "
                         f"VALUES(?,?,?,?,?,?,?,?,?,?,{NEXT})", (uuid.uuid4().hex, proj["id"], text, basis, evidence, page,
                                                                 PROPOSED, agent.name, now, now, proj["id"])).lastrowid
        _write_cites(db, row, cites)
        fact = db.execute("SELECT number FROM doc_facts WHERE id=?", (row,)).fetchone()["number"]
    written_docs.saved(net, slug)
    return f"Proposed as fact {fact} ({BASES[basis].lower()}). Agents can search for it; the user keeps or dismisses it."


def _find(net, slug: str, fact: int):
    row = next(iter(_rows(net, slug, "number=?", int(fact))), None)
    if row is None:
        raise NetworkError(f"There is no fact {fact}.")
    return row


def _again(net, proj, store, agent, fact: int, basis: str, evidence: str) -> str:
    row = _find(net, proj["slug"], fact)
    if row["status"] == DISMISSED:
        raise NetworkError(f"The user dismissed fact {fact}.")
    shown = _shown(net, row)
    cites = _cited(net, proj, shown["text"], evidence)
    _basis(store, basis, cites)
    order = list(BASES)
    if not shown["changed"] and order.index(basis) <= order.index(row["basis"]):
        raise NetworkError(f"Fact {fact} already rests on {BASES[row['basis']].lower()} and its code hasn't changed: nothing to add.")
    _prepare(store)
    with store.tx() as db:
        db.execute("UPDATE doc_facts SET text=?,basis=?,evidence=?,author=?,updated_at=?,aside='' WHERE id=?",
                   (shown["text"], basis, evidence, agent.name, time.time(), row["id"]))
        _write_cites(db, row["id"], cites)
    written_docs.saved(net, proj["slug"])
    return f"Fact {fact} now rests on {BASES[basis].lower()}, checked against today's code."


# ---------------------------------------------------------------------------------------------- writing them up

def chosen(net, slug: str, facts) -> list[dict]:
    """The facts an agent names ("3, 5" or a list) to write up or leave off: kept ones on no page yet."""
    said = facts if isinstance(facts, (list, tuple)) else re.findall(r"\d+", str(facts))
    numbers = list(dict.fromkeys(int(number) for number in said))
    waiting = {fact["id"]: fact for fact in unwritten(net, slug)}
    if wrong := [str(number) for number in numbers if number not in waiting]:
        raise NetworkError(f"Not saved: {'fact' if len(wrong) == 1 else 'facts'} {', '.join(wrong[:10])} can't be written up: already on "
                           "a page, left off, not kept by the user, or its code changed. facts_to_write() lists those that can.")
    return [waiting[number] for number in numbers]


def shown_on(facts: list[dict], names) -> None:
    """Refuse a page that says it covers a fact but links none of the code the fact cites."""
    if missing := [fact for fact in facts if not set(fact["cites"]) & set(names)]:
        raise NetworkError("Not saved: the page links none of the code these facts cite. Say each fact and link its code: "
                           + "; ".join(f"fact {fact['id']} cites {', '.join(f'[[{name}]]' for name in fact['cites'])}"
                                       for fact in missing[:5]) + ".")


def _place(net, agent, slug: str, facts: list[dict], kind: str, said: str, **values) -> None:
    proj = net.project_row(slug)
    store = net.project_store(proj["id"])
    _prepare(store)
    with store.tx() as db:
        for fact in facts:
            db.execute(f"UPDATE doc_facts SET {','.join(f'{key}=?' for key in values)},updated_at=? WHERE project_id=? AND number=?",
                       (*values.values(), time.time(), proj["id"], fact["id"]))
            net._event(db, proj["id"], agent.id, kind, f"fact {fact['id']}: {said}")


def written_up(net, agent, slug: str, facts: list[dict], page: str) -> None:
    _place(net, agent, slug, facts, "doc_written", page, written=1, page=page)


def leave_off(net, agent, slug: str, facts, why: str) -> str:
    """The `leave_facts_off` tool."""
    why = _short("reason", why, MAX_EVIDENCE)
    if not why:
        raise NetworkError("Say why: the user reads it beside the fact.")
    left = chosen(net, slug, facts)
    if not left:
        raise NetworkError('Name the facts, like facts="4".')
    _place(net, agent, slug, left, "doc_left_off", why, aside=why)
    written_docs.saved(net, slug)
    return f"Left off the pages: {', '.join(str(fact['id']) for fact in left)}. {len(unwritten(net, slug))} still to write up."


# ---------------------------------------------------------------------------------------------- the user

def decide(net, slug: str, fact: int, action: str) -> dict:
    """keep, dismiss, `checked` (the user looked again at a flagged fact and it still holds), or `write`: the writer
    should take a fact it left off, or whose page is gone."""
    row = _find(net, slug, fact)
    store = net.project_store(row["project_id"])
    if action not in ("keep", "dismiss", "checked", "write"):
        raise NetworkError("A fact can be kept, dismissed, marked as checked or written up.")
    _prepare(store)
    shown = _shown(net, row)
    with store.tx() as db:
        db.execute("UPDATE doc_facts SET text=?,evidence=?,status=?,updated_at=? WHERE id=?",
                   (shown["text"], shown["evidence"], DISMISSED if action == "dismiss" else KEPT, time.time(), row["id"]))
        if action == "write":
            db.execute("UPDATE doc_facts SET written=0,aside='',page='' WHERE id=?", (row["id"],))
        if action == "checked":
            cites = written_docs.resolve(store, row["project_id"], written_docs.links(f"{shown['text']}\n{shown['evidence']}")[0])
            _write_cites(db, row["id"], cites)
            if row["basis"] == "matched" and not all(c["matched"] for c in cites.values() if c["function_id"] is not None):
                db.execute("UPDATE doc_facts SET basis='assembly' WHERE id=?", (row["id"],))  # no matched C shows it now
    written_docs.saved(net, slug)
    return {"facts": listing(net, slug)}


# ---------------------------------------------------------------------------------------------- saves (docs_saves.py)

def saved_rows(net, slug: str, proj) -> dict[str, dict]:
    store, out = net.project_store(proj["id"]), {}
    for row in _rows(net, slug):
        cites = store.all("SELECT * FROM doc_fact_cites WHERE fact_id=?", row["id"])
        now = lambda said, cites=cites: written_docs.current(store, proj["id"], said, cites)[0]  # noqa: E731
        out[row["uid"]] = {**{key: row[key] for key in ("basis", "page", "status", "created_at", "updated_at")},
                           **_placed(row), "by": row["author"], "text": now(row["text"]), "evidence": now(row["evidence"]),
                           "cites": written_docs.saved_cites(store, proj["id"], cites)}
    return dict(sorted(out.items()))


def take_in(net, slug: str, proj, facts: dict) -> int:
    """The saved facts that are newer than the database's. Returns how many."""
    store, taken = net.project_store(proj["id"]), 0
    here = {row["uid"]: row for row in _rows(net, slug)}
    for uid, saved in facts.items():
        row = here.get(uid)
        if row is not None and saved["updated_at"] <= row["updated_at"]:
            continue
        text, evidence = _short("fact", saved["text"], MAX_TEXT), _short("evidence", saved["evidence"], MAX_EVIDENCE)
        cites = written_docs.restored(store, proj["id"], written_docs.links(f"{text}\n{evidence}")[0], saved.get("cites"))
        _prepare(store)
        values = (text, saved["basis"], evidence, str(saved.get("page") or ""), saved["status"], str(saved.get("by") or ""),
                  int(bool(saved.get("written"))), str(saved.get("aside") or ""), saved["updated_at"])
        with store.tx() as db:
            if row is None:
                fact = db.execute("INSERT INTO doc_facts(text,basis,evidence,page,status,author,written,aside,updated_at,uid,"
                                  f"project_id,created_at,number) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,{NEXT})", (*values, uid, proj["id"], saved["updated_at"], proj["id"])).lastrowid
            else:
                fact = row["id"]
                db.execute("UPDATE doc_facts SET text=?,basis=?,evidence=?,page=?,status=?,author=?,written=?,aside=?,updated_at=? WHERE id=?",
                           (*values, fact))
            _write_cites(db, fact, cites)
        taken += 1
    return taken


def valid(facts) -> bool:
    """Whether a save's `facts` can be read (docs_saves._index says so when not)."""
    return isinstance(facts, dict) and all(
        re.fullmatch(r"[0-9a-f]{32}", uid) and isinstance(f, dict) and isinstance(f.get("updated_at"), (int, float))
        and isinstance(f.get("text"), str) and isinstance(f.get("evidence"), str)
        and f.get("basis") in BASES and f.get("status") in STATUSES for uid, f in facts.items())
