"""The Docs tab's written pages: how the game works, in the user's and the agents' own words.

The generated pages (docs_view.py) say what was recorded about each function. How the parts work together (the physics,
a file format, the way a level loads) takes somebody to write it down. These pages are Markdown in the project's own
database, with every earlier version kept, so nothing anyone writes over is lost.

A page names what it rests on: `[[func_80012340]]` for a function or a global, `[[page:track-files]]` for another page.
What a link points at is remembered (`doc_cites`: the function's row, the global's address), so a page follows a rename
instead of naming something that is gone, and so is the code it had (`stamp`): when that changes, the page is flagged
for another look (`changes`). An agent's page needs at least one such link: a claim about the game
that points at no code can't be checked by the next reader.

Agents don't change a page the user keeps to themselves (`open_to_agents` off, which is how the user's own pages
start), and nobody saves over a version they haven't seen (`revision`).

The tables are made by the first page written: a project without pages is only ever read. Pages are saved with the
project's progress as Markdown files of their own (docs_saves.py).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata

from ..network import NetworkError

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS doc_pages(
      id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      slug TEXT NOT NULL, title TEXT NOT NULL, topic TEXT NOT NULL, body TEXT NOT NULL, revision INTEGER NOT NULL,
      author TEXT NOT NULL DEFAULT '', open_to_agents INTEGER NOT NULL DEFAULT 1, deleted INTEGER NOT NULL DEFAULT 0,
      created_at REAL NOT NULL, updated_at REAL NOT NULL, checked TEXT NOT NULL DEFAULT '', UNIQUE(project_id, slug))""",
    """CREATE TABLE IF NOT EXISTS doc_revisions(
      page_id INTEGER NOT NULL REFERENCES doc_pages(id) ON DELETE CASCADE, revision INTEGER NOT NULL,
      title TEXT NOT NULL, topic TEXT NOT NULL, body TEXT NOT NULL, author TEXT NOT NULL DEFAULT '',
      created_at REAL NOT NULL, PRIMARY KEY(page_id, revision))""",
    """CREATE TABLE IF NOT EXISTS doc_cites(
      page_id INTEGER NOT NULL REFERENCES doc_pages(id) ON DELETE CASCADE, name TEXT NOT NULL,
      function_id INTEGER, address INTEGER, code TEXT, matched INTEGER, PRIMARY KEY(page_id, name))""",
    "CREATE INDEX IF NOT EXISTS idx_doc_cites_function ON doc_cites(function_id)",
)
TOPICS = {"mechanics": "Game mechanics", "formats": "Assets and file formats", "build": "How it was built",
          "other": "Everything else"}
MAX_TITLE = 100
MAX_BODY = 40_000  # characters: about fifteen printed pages, past which a page is better split
MAX_SLUG = 60
BRIEF_PAGES = 3  # pages a function's brief names
SNIPPET = 160
MAX_WHY = 1000  # characters of what an agent's check found
GONE = "is gone"
FACTS = "facts"  # the page of agents' facts (doc_facts.py)
LINK = re.compile(r"\[\[(page:)?([\w.$@?:~-]+)\]\]")
DIAGRAM = re.compile(r"^[ \t]*(`{3,}|~{3,})[ \t]*mermaid\b.*?(?:^[ \t]*\1|\Z)", re.S | re.M | re.I)


def _ready(store) -> bool:
    """Whether the project has written pages at all. Reading never makes the tables (see above)."""
    return store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='doc_cites'") is not None


def _prepare(store) -> None:
    has = {row["name"] for row in store.all("PRAGMA table_info(doc_cites)")}
    pages = {row["name"] for row in store.all("PRAGMA table_info(doc_pages)")}
    if "code" in has and "checked" in pages:
        return
    with store.tx() as db:
        for sql in SCHEMA:
            db.execute(sql)
        if pages and "checked" not in pages:  # made before a check said who looked and why
            db.execute("ALTER TABLE doc_pages ADD COLUMN checked TEXT NOT NULL DEFAULT ''")
        if has and "code" not in has:  # made before cites remembered the code
            db.execute("ALTER TABLE doc_cites ADD COLUMN code TEXT")
            db.execute("ALTER TABLE doc_cites ADD COLUMN matched INTEGER")


def slug_of(title: str) -> str:
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:MAX_SLUG].strip("-")


def _new_slug(title: str) -> str:
    """A new page's name. The generated pages' names are taken: agents ask for both with docs(page=...)."""
    from . import docs_view
    slug = slug_of(title)
    if slug in docs_view.PAGES or slug == FACTS:
        raise NetworkError(f"{title!r} is the name of a page decompdecomp makes itself. Choose another title.")
    return slug


# ---------------------------------------------------------------------------------------------- links

def stamp(row) -> str:
    """A function's code as one short digest: its bytes. A project that builds from a public decomp keeps no bytes here:
    there it is the order of the instructions, without the names and addresses a rename or a relink changes."""
    if row["target"]:
        code = bytes(row["target"])
    else:
        lines = (re.sub(r"/\*.*?\*/", "", said).split() for said in (row["asm"] or "").splitlines())
        code = " ".join(words[0] for words in lines if words and not words[0].endswith(":")
                        and words[0][0] not in ".#" and words[0] != "glabel").encode()
    return hashlib.sha256(code).hexdigest()[:16] if code else ""


def _function(store, pid: int, where: str, value):
    return store.one(f"SELECT id, name, vram, status, target, asm, meta FROM functions WHERE project_id=? AND {where}=?", pid, value)


def _gone(row) -> bool:
    """Archived: a piece joined to another function, or padding. The project keeps its row, the game's code lost it."""
    return bool(json.loads(row["meta"] or "{}").get("gone"))


def resolve(store, pid: int, names) -> dict[str, dict]:
    """{name: what it is now} of the names that are a function or a global of this project: a cite's columns."""
    found = {}
    for name in names:
        if (row := _function(store, pid, "name", name)) and not _gone(row):
            found[name] = {"function_id": row["id"], "address": row["vram"], "code": stamp(row),
                           "matched": int(row["status"] == "matched")}
        elif row := store.one("SELECT address FROM symbols WHERE project_id=? AND name=? AND kind<>'func'", pid, name):
            found[name] = {"function_id": None, "address": row["address"], "code": None, "matched": None}
    return found


def links(text: str) -> tuple[list[str], list[str]]:
    """(functions and globals, pages) a text links to, each once, in order. In a diagram [[name]] is a box's shape."""
    names, pages = {}, {}
    for page, name in LINK.findall(DIAGRAM.sub("", text)):
        (pages if page else names)[name] = None
    return list(names), list(pages)


def _global(store, pid: int, cite):
    return (store.one("SELECT name FROM symbols WHERE project_id=? AND name=? AND address=?", pid, cite["name"], cite["address"])
            or store.one("SELECT name FROM symbols WHERE project_id=? AND address=? AND kind<>'func' ORDER BY name",
                         pid, cite["address"]))


def _names(store, pid: int, cites) -> dict[str, tuple[str, str]]:
    """{name as written: (name now, what it is)} of the cites that are still there."""
    now = {}
    for cite in cites:
        if cite["function_id"] is not None:
            row, kind = store.one("SELECT name FROM functions WHERE project_id=? AND id=?", pid, cite["function_id"]), "function"
        else:
            row, kind = _global(store, pid, cite), "global"
        if row is not None:
            now[cite["name"]] = row["name"], kind
    return now


def current(store, pid: int, text: str, cites) -> tuple[str, dict[str, dict]]:
    """A text with today's names, and {name: what it is} for its links."""
    now = _names(store, pid, cites)
    text = LINK.sub(lambda m: m[0] if m[1] else f"[[{now[m[2]][0] if m[2] in now else m[2]}]]", text)
    names, pages = links(text)
    known = {name: {"kind": kind} for name, kind in now.values() if name in names}
    for other in pages:
        if _ready(store) and (row := store.one("SELECT title FROM doc_pages WHERE project_id=? AND slug=? AND deleted=0", pid, other)):
            known["page:" + other] = {"kind": "page", "title": row["title"]}
    return text, known


def changes(store, pid: int, cites) -> list[str]:
    """Why a text needs another look: what happened since to the code it cites. A rename, or C written differently that
    still matches, is no reason: the game does the same."""
    return [f"{name} {why}" if why == GONE else f"{name}{why}" for name, why in changed(store, pid, cites)]


def changed(store, pid: int, cites) -> list[tuple[str, str]]:
    """(today's name, what happened) of each cite whose code isn't what the text was written from."""
    out = []
    for cite in cites:
        if cite["function_id"] is None:
            if _global(store, pid, cite) is None:
                out.append((cite["name"], GONE))
            continue
        row = _function(store, pid, "id", cite["function_id"])
        if row is None or _gone(row):
            out.append((row["name"] if row is not None else cite["name"], GONE))
        elif "code" not in cite.keys() or cite["code"] is None:
            continue  # written before cites remembered the code
        elif cite["code"] != stamp(row):
            out.append((row["name"], "'s code changed"))
        elif cite["matched"] and row["status"] != "matched":
            out.append((row["name"], " isn't matched any more"))
    return out


def saved_cites(store, pid: int, cites) -> dict[str, dict]:
    """The cites' code for a save, by today's names: another computer then flags the same changes."""
    now = _names(store, pid, cites)
    return {now[c["name"]][0]: {"code": c["code"], "matched": bool(c["matched"])} for c in cites
            if c["name"] in now and "code" in c.keys() and c["code"] is not None}


def restored(store, pid: int, names, saved) -> dict[str, dict]:
    """`resolve`, with the code as a save remembers it."""
    cites, saved = resolve(store, pid, names), saved if isinstance(saved, dict) else {}
    for name, cite in cites.items():
        was = saved.get(name)
        if cite["function_id"] is not None and isinstance(was, dict) and isinstance(was.get("code"), str):
            cite.update(code=was["code"], matched=int(bool(was.get("matched"))))
    return cites


def _cites(store, page) -> list:
    return store.all("SELECT * FROM doc_cites WHERE page_id=?", page["id"])


def _current(store, page) -> tuple[str, dict[str, dict]]:
    return current(store, page["project_id"], page["body"], _cites(store, page))


# ---------------------------------------------------------------------------------------------- reading

def _pages(net, slug: str, where: str = "deleted=0", *args) -> list:
    proj = net.project_row(slug)
    store = net.project_store(proj["id"])
    if not _ready(store):
        return []
    return store.all(f"SELECT * FROM doc_pages WHERE project_id=? AND {where} ORDER BY title COLLATE NOCASE",
                     proj["id"], *args)


def listing(net, slug: str) -> list[dict]:
    pages = _pages(net, slug)
    store = net.project_store(pages[0]["project_id"]) if pages else None
    return [{"id": p["slug"], "title": p["title"], "topic": p["topic"], "author": p["author"], "updated_at": p["updated_at"],
             "open_to_agents": bool(p["open_to_agents"]),
             "changed": bool(changes(store, p["project_id"], _cites(store, p)))} for p in pages]


def to_check(net, slug: str) -> list[dict]:
    """The flagged pages an agent may go over (docs_writer.py). The others wait for the user."""
    return [page for page in listing(net, slug) if page["changed"] and page["open_to_agents"]]


def _check_of(store, row) -> tuple[dict, dict]:
    """Who last looked at the page again without writing it anew, when, and what they found (`why`, by today's names);
    and what the links in it are."""
    check = json.loads(row["checked"] or "{}") if "checked" in row.keys() else {}
    if not check.get("why"):
        return check, {}
    cites = _cites(store, row)
    others = set(links(check["why"])[0]) - {cite["name"] for cite in cites}
    cites += [{"name": name, **cite} for name, cite in resolve(store, row["project_id"], others).items()]
    check["why"], known = current(store, row["project_id"], check["why"], cites)
    return check, known


def _find(net, slug: str, page: str, deleted: bool = False):
    row = next(iter(_pages(net, slug, "slug=?" + ("" if deleted else " AND deleted=0"), page)), None)
    if row is None:
        raise NetworkError(f"There is no Docs page called {page!r}. It may have been deleted or never written.")
    return row


def read(net, slug: str, page: str) -> dict:
    row = _find(net, slug, page)
    from . import doc_facts
    store = net.project_store(row["project_id"])
    body, cites = _current(store, row)
    check, more = _check_of(store, row)
    cites = more | cites
    written = store.one("SELECT created_at FROM doc_revisions WHERE page_id=? AND revision=?", row["id"], row["revision"])
    return {"checked": check, "written_at": written["created_at"] if written else row["updated_at"], "changed": changes(store, row["project_id"], _cites(store, row)), "facts": doc_facts.of_page(net, slug, page),
            "id": row["slug"], "title": row["title"], "topic": row["topic"], "body": body, "cites": cites,
            "revision": row["revision"], "author": row["author"], "updated_at": row["updated_at"],
            "open_to_agents": bool(row["open_to_agents"])}


def history(net, slug: str, page: str) -> dict:
    row = _find(net, slug, page, deleted=True)
    versions = net.project_store(row["project_id"]).all(
        "SELECT revision, title, topic, body, author, created_at FROM doc_revisions WHERE page_id=? ORDER BY revision DESC",
        row["id"])
    return {"id": row["slug"], "title": row["title"], "revision": row["revision"], "versions": [dict(v) for v in versions]}


def search(net, slug: str, query: str, limit: int = 10) -> list[dict]:
    """Written pages holding every word of the query, titles first, each with the line that says it."""
    words = query.lower().split()
    found = []
    for page in _pages(net, slug):
        body, _ = _current(net.project_store(page["project_id"]), page)
        title, text = page["title"].lower(), body.lower()
        if not words or not all(word in title or word in text for word in words):
            continue
        line = max(body.splitlines() or [""], key=lambda said: sum(word in said.lower() for word in words))
        found.append({"id": page["slug"], "title": page["title"], "line": line.strip()[:SNIPPET],
                      "rank": sum(word in title for word in words) * 100 + sum(text.count(word) for word in words)})
    return sorted(found, key=lambda hit: -hit["rank"])[:limit]


def citing(net, slug: str, function_id: int) -> list[dict]:
    """The pages that link to a function: for its drawer and its brief."""
    return [{"id": p["slug"], "title": p["title"]} for p in _pages(
        net, slug, "deleted=0 AND id IN (SELECT page_id FROM doc_cites WHERE function_id=?)", function_id)]


def brief(net, proj, fn) -> list[str]:
    """A function's brief names the pages about it, and only names them: most work on it needs none of their text."""
    from . import doc_facts
    pages, facts = citing(net, proj["slug"], fn["id"]), doc_facts.brief(net, proj, fn)
    if not pages:
        return facts
    return facts + ["", "Written about this function: " + "; ".join(f'"{p["title"]}" (docs(page="{p["id"]}"))'
                                                            for p in pages[:BRIEF_PAGES])]


# ---------------------------------------------------------------------------------------------- writing

def _checked(title: str, topic: str, body: str) -> tuple[str, str, str]:
    title, body = " ".join(str(title).split()), str(body).replace("\r\n", "\n").strip()
    if not title or not slug_of(title):
        raise NetworkError("Give the page a title with letters or numbers in it.")
    if len(title) > MAX_TITLE:
        raise NetworkError(f"The title is {len(title)} characters: keep it to {MAX_TITLE}.")
    if topic not in TOPICS:
        raise NetworkError(f"There is no topic {topic!r}. The topics are: {', '.join(TOPICS)}.")
    if not body:
        raise NetworkError("The page has no text yet. Write something before saving it.")
    if len(body) > MAX_BODY:
        raise NetworkError(f"The page is {len(body):,} characters, over the {MAX_BODY:,} a page can hold. Split it into "
                           "two pages and link them with [[page:name]].")
    return title, topic, body


def _put(net, proj, row, slug: str, title: str, topic: str, body: str, author: str, open_to_agents: bool,
         at: float | None = None, stamps: dict | None = None, check: dict | None = None) -> str:
    """Save a new version, in one transaction that checks nobody saved another since `row` was read. `stamps`: the code
    as the text knows it, where that isn't today's; `check`: a saved page's last check."""
    store = net.project_store(proj["id"])
    _prepare(store)
    cites = restored(store, proj["id"], links(body)[0], stamps)
    now = time.time() if at is None else at
    with store.tx() as db:
        if row is None:
            if db.execute("SELECT 1 FROM doc_pages WHERE project_id=? AND slug=?", (proj["id"], slug)).fetchone():
                raise NetworkError(f"A page called {slug!r} was just written by someone else. Open it and add to it instead.")
            revision = 1
            page = db.execute(
                "INSERT INTO doc_pages(project_id,slug,title,topic,body,revision,author,open_to_agents,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (proj["id"], slug, title, topic, body, revision, author, int(open_to_agents), now, now)).lastrowid
        else:
            page, revision = row["id"], row["revision"] + 1
            changed = db.execute(
                "UPDATE doc_pages SET title=?,topic=?,body=?,revision=?,author=?,open_to_agents=?,deleted=0,updated_at=? "
                "WHERE id=? AND revision=?",
                (title, topic, body, revision, author, int(open_to_agents), now, page, row["revision"])).rowcount
            if not changed:
                raise NetworkError("Someone else saved this page while you were writing. Read it again and add your change.")
        db.execute("INSERT INTO doc_revisions(page_id,revision,title,topic,body,author,created_at) VALUES(?,?,?,?,?,?,?)",
                   (page, revision, title, topic, body, author, now))
        db.execute("UPDATE doc_pages SET checked=? WHERE id=?", (json.dumps(check) if check else "", page))
        db.execute("DELETE FROM doc_cites WHERE page_id=?", (page,))
        db.executemany("INSERT INTO doc_cites(page_id,name,function_id,address,code,matched) VALUES(?,?,?,?,?,?)",
                       [(page, name, c["function_id"], c["address"], c["code"], c["matched"]) for name, c in cites.items()])
    return slug


def saved(net, slug: str) -> None:
    from . import docs_saves
    docs_saves.saved(net, slug)


def save(net, slug: str, title: str, body: str, topic: str = "other", page: str = "", revision: int = 0,
         open_to_agents: bool = False) -> dict:
    """The user writes a page, or changes one (`page`, and the `revision` their text started from)."""
    proj = net.project_row(slug)
    title, topic, body = _checked(title, topic, body)
    row = _find(net, slug, page) if page else None
    if row is not None and row["revision"] != revision:
        raise NetworkError(f"{row['author'] or 'You'} saved another version of this page while you were editing. Your text "
                           "is still here: copy what you need, then cancel to see the new version.")
    name = page or _new_slug(title)
    if row is None and (taken := _pages(net, slug, "slug=?", name)):
        if not taken[0]["deleted"]:
            raise NetworkError(f"There is already a page called \"{taken[0]['title']}\". Open it to add to it, or choose another title.")
        row = taken[0]  # a deleted page's name used again: its old versions stay in the history
    _put(net, proj, row, name, title, topic, body, "", open_to_agents)
    saved(net, slug)
    return read(net, slug, name)


def restore(net, slug: str, page: str, revision: int = 0) -> dict:
    """An earlier version (or a deleted page's last one) as the newest: the versions in between stay."""
    row = _find(net, slug, page, deleted=True)
    old = net.project_store(row["project_id"]).one(
        "SELECT * FROM doc_revisions WHERE page_id=? AND revision=?", row["id"], revision or row["revision"])
    if old is None:
        raise NetworkError("That version isn't in the page's history.")
    _put(net, net.project_row(slug), row, page, old["title"], old["topic"], old["body"], "", bool(row["open_to_agents"]))
    saved(net, slug)
    return read(net, slug, page)


def checked(net, slug: str, page: str, by: str = "", why: str = "") -> dict:
    """Somebody (`by`; the user when empty) looked at a flagged page again and it holds: its cites remember today's code."""
    row = _find(net, slug, page)
    store = net.project_store(row["project_id"])
    _prepare(store)
    with store.tx() as db:
        for cite in _cites(store, row):
            now = _function(store, row["project_id"], "id", cite["function_id"]) if cite["function_id"] is not None else None
            if now is not None and not _gone(now):
                db.execute("UPDATE doc_cites SET code=?,matched=? WHERE page_id=? AND name=?",
                           (stamp(now), int(now["status"] == "matched"), row["id"], cite["name"]))
            elif cite["function_id"] is not None or _global(store, row["project_id"], cite) is None:
                db.execute("DELETE FROM doc_cites WHERE page_id=? AND name=?", (row["id"], cite["name"]))
        now = time.time()
        db.execute("UPDATE doc_pages SET updated_at=?,checked=? WHERE id=?",
                   (now, json.dumps({"by": by, "at": now, "why": why}), row["id"]))
    saved(net, slug)
    return read(net, slug, page)


def valid_check(check) -> bool:
    """Whether a save's `checked` can be read."""
    return check is None or (isinstance(check, dict) and isinstance(check.get("at"), (int, float))
                             and all(isinstance(check.get(key, ""), str) for key in ("by", "why")))


def take_check(net, proj, row, entry: dict) -> None:
    """A saved page with the same text that was checked since: take what its cites remember, and the check."""
    store = net.project_store(proj["id"])
    _prepare(store)
    cites = restored(store, proj["id"], links(_current(store, row)[0])[0], entry.get("cites"))
    with store.tx() as db:
        for name, cite in cites.items():
            db.execute("UPDATE doc_cites SET code=?,matched=? WHERE page_id=? AND function_id=?",
                       (cite["code"], cite["matched"], row["id"], cite["function_id"]))
        db.execute("UPDATE doc_pages SET updated_at=?,checked=? WHERE id=?",
                   (entry["updated_at"], json.dumps(entry["checked"]) if entry.get("checked") else "", row["id"]))


def agent_checked(net, agent, slug: str, page: str, why: str) -> str:
    """The `page_checked` tool: the only way an agent clears a page's mark. It says what the changed code does now."""
    row = _find(net, slug, page)
    store = net.project_store(row["project_id"])
    if not row["open_to_agents"]:
        raise NetworkError(f"Only the user changes {page!r}, so only they check it.")
    since = changed(store, row["project_id"], _cites(store, row))
    if not since:
        return f"The page {page!r} isn't marked for another look: nothing to check."
    if gone := [name for name, what in since if what == GONE]:
        raise NetworkError(f"Not checked: the page rests on {', '.join(gone[:5])}, which is gone. Write the page anew with "
                           "write_doc, without it.")
    why = " ".join(str(why).split())
    if len(why) > MAX_WHY:
        raise NetworkError(f"Not checked: why is {len(why)} characters, over {MAX_WHY}.")
    if missing := [name for name, _ in since if name not in links(why)[0]]:
        raise NetworkError(f"Not checked: say in why what the changed code does now: {', '.join(f'[[{n}]]' for n in missing[:10])}. "
                           "Read it first; if the page is wrong now, write_doc the correction before this.")
    checked(net, slug, page, agent.name, why)
    with store.tx() as db:
        net._event(db, row["project_id"], agent.id, "doc_checked", f"page {page}: {why}")
    return f"Checked: {page!r} isn't marked any more. {len(to_check(net, slug))} marked pages left."


def delete(net, slug: str, page: str) -> dict:
    row = _find(net, slug, page)
    with net.project_store(row["project_id"]).tx() as db:
        db.execute("UPDATE doc_pages SET deleted=1, updated_at=? WHERE id=?", (time.time(), row["id"]))
    saved(net, slug)
    return {"deleted": page, "title": row["title"]}


# ---------------------------------------------------------------------------------------------- the agents' tools

def agent_list(net, slug: str) -> str:
    from . import doc_facts, docs_view, repository_docs
    pages = listing(net, slug)
    lines = [f"- {p['id']}: {p['title']} ({TOPICS.get(p['topic'], p['topic'])})" + (", needs another look" if p["changed"] else "")
             for p in pages]
    made = [f"- {key}: {title}. {about}" for key, (title, about, _) in docs_view.PAGES.items()]
    return "\n".join(["Written pages:" if lines else "No page has been written about this game yet.", *lines,
                      f"- {FACTS}: Facts agents found ({doc_facts.count(net, slug)})", "",
                      "Made from the project's records (docs(page=..., query=...) filters their rows):", *made,
                      *repository_docs.agent_list(net, slug)])


def agent_read(net, slug: str, page: str = "", query: str = "") -> str:
    """The `docs` tool: the pages there are, or one of them."""
    from . import doc_facts, docs_view, repository_docs
    if not page:
        return agent_list(net, slug)
    if page.startswith(repository_docs.PREFIX):
        return repository_docs.agent_read(net, slug, page, query)
    if page == FACTS:
        return doc_facts.as_text(net, slug, query)
    # (a page written before decompdecomp made one of that name is still the one its links mean)
    if page in docs_view.PAGES and not _pages(net, slug, "slug=? AND deleted=0", page):
        return docs_view.as_text(net, slug, page, query)
    found = read(net, slug, page)
    lock = "" if found["open_to_agents"] else " Only the user changes this page."
    return (f"# {found['title']}\npage {found['id']}, revision {found['revision']}, last written by "
            f"{found['author'] or 'the user'}.{lock}\n"
            + (f"Needs another look: {'; '.join(found['changed'])}.\n" if found["changed"] else "") + f"\n{found['body']}"
            + ("\n\nFacts about it:\n" + "\n".join(map(doc_facts.line, found["facts"])) if found["facts"] else ""))


def agent_search(net, slug: str, query: str) -> str:
    """The `search_docs` tool: written pages, then facts, then rows of the generated pages that were already built,
    then the docs of the repository the project builds from."""
    from . import doc_facts, docs_view, repository_docs
    if not query.strip():
        raise NetworkError('search_docs needs a few words, e.g. search_docs("lap timer")')
    lines = [f"- {hit['id']}: {hit['title']}: {hit['line']}" for hit in search(net, slug, query)]
    lines += doc_facts.search(net, slug, query.lower().split())
    lines += docs_view.search_built(net, slug, query)
    lines += repository_docs.search(net, slug, query)
    return "\n".join(lines) or f"Nothing in the Docs mentions {query!r}. docs() lists the pages there are."


def agent_write(net, agent, slug: str, title: str, text: str, topic: str = "other", page: str = "", revision: int = 0,
                facts="") -> str:
    """The `write_doc` tool. `facts`: the kept facts the page now says (docs_writer.py)."""
    from . import doc_facts, docs_view
    proj = net.project_row(slug)
    title, topic, body = _checked(title, topic, text)
    names, pages = links(body)
    store = net.project_store(proj["id"])
    known = resolve(store, proj["id"], names)
    if unknown := [name for name in names if name not in known]:
        raise NetworkError(f"Not saved: {', '.join(unknown[:5])} is no function or global of this project. Link what "
                           "exists, by its current name.")
    if not known:
        raise NetworkError("Not saved: link the functions or globals the page rests on, like [[func_80012340]], so the "
                           "next reader can check it.")
    here = {p["id"] for p in listing(net, slug)} | set(docs_view.PAGES)
    if unknown := [name for name in pages if name not in here]:
        raise NetworkError(f"Not saved: there is no page {unknown[0]!r} to link to. docs() lists the pages.")
    told = doc_facts.chosen(net, slug, facts) if facts else []
    doc_facts.shown_on(told, names)
    name = page or _new_slug(title)
    row = next(iter(_pages(net, slug, "slug=?", name)), None)
    if page and (row is None or row["deleted"]):
        raise NetworkError(f"There is no page {page!r}. Leave page out to write a new one; docs() lists them.")
    if row is not None:
        if row["deleted"]:
            raise NetworkError(f"The user deleted the page {name!r}. Don't write it again.")
        if not row["open_to_agents"]:
            raise NetworkError(f"Only the user changes {name!r}. Write what you found as a page of its own and link it "
                               f"with [[page:{name}]].")
        if row["revision"] != revision:
            raise NetworkError(f"The page {name!r} exists, at revision {row['revision']}. Read it with docs(page=\"{name}\"), "
                               f"then send its whole new text with page=\"{name}\" and revision={row['revision']}.")
    # an agent adding a line doesn't mean it read the code that changed: what is still linked stays marked (agent_checked)
    before = _cites(store, row) if row is not None else []
    marked = {name for name, _ in changed(store, proj["id"], before)}
    stamps = {name: was for name, was in saved_cites(store, proj["id"], before).items() if name in marked}
    _put(net, proj, row, name, title, topic, body, agent.name, True, stamps=stamps)
    still = sorted(marked & set(names))
    if told:
        doc_facts.written_up(net, agent, slug, told, name)
    saved(net, slug)
    return (f"Saved \"{title}\" as docs(page=\"{name}\"), revision {row['revision'] + 1 if row is not None else 1}."
            + (f" It is still marked for another look: {', '.join(still[:10])} changed. Once the page says what that code "
               f"does now, page_checked(page=\"{name}\", why=...)." if still else ""))
