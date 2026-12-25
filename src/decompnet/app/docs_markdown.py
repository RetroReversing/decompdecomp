"""The Docs tab as Markdown files somebody reads on GitHub, and as the text the public progress page draws.

A written page names code as `[[func_80012340]]`, which only the app understands. In a repository each of those is an
ordinary link to the function's C (`linked`), and the name stays in the link's title, so `unlinked` gives back exactly
what was written: a page edited on GitHub comes back into the app with its links.

The pages made from the project's records (docs_view.py) go too, as tables. They are taken as last built: building one
of a large game takes seconds, so only `refresh`, for work that already runs in the background, builds them again.
"""

from __future__ import annotations

import logging
import re
import time
from urllib.parse import quote

from . import view_cache, written_docs

log = logging.getLogger("decompdecomp")
REFRESH_SECONDS = 86_400  # what the records say changes slowly, and each rebuild is a commit
ROWS = 500  # of a section: past this a table is a database, and the app has it
NAMES = 5  # functions named in a row that lists them
LINKED = re.compile(r'\[(?:\\.|[^\]\\\n])*\]\([^()\s]*\s"\[\[((?:page:)?[\w.$@?:~-]+)\]\]"\)')
# Code is left as it was written: a link inside it would show its Markdown
CODE = re.compile(r"(^[ \t]*(`{3,}|~{3,}).*?(?:^[ \t]*\2[^\n]*$|\Z)|(`+)(?!`).+?(?<!`)\3(?!`))", re.S | re.M)


def _outside_code(text: str, change) -> str:
    out, at = [], 0
    for code in CODE.finditer(text):
        out += [change(text[at:code.start()]), code[0]]
        at = code.end()
    return "".join([*out, change(text[at:])])


def _label(text: str) -> str:
    return re.sub(r"([\[\]\\|_*`<])", r"\\\1", text)


def linked(text: str, target, comes_back: bool = True) -> str:
    """A text with its [[links]] as Markdown's. `target(name)`: (label, address), or None where there is nothing to lead
    to: the link stays as written then, or only names it in a page that is never read back."""
    def one(match):
        name = (match[1] or "") + match[2]
        to = target(name)
        return f'[{_label(to[0])}]({quote(to[1], safe="/.")} "[[{name}]]")' if to else match[0] if comes_back else _code(match[2])
    return _outside_code(text, lambda part: written_docs.LINK.sub(one, part))


def unlinked(text: str) -> str:
    return LINKED.sub(r"[[\1]]", text)


# ---------------------------------------------------------------------------------------------- the generated pages

def _plain(value) -> str:
    return re.sub(r"([\\|<`*\[\]])", r"\\\1", " ".join(str(value).split()))


def _named(name: str) -> str:
    link = f"[[{name}]]"
    return link if written_docs.LINK.fullmatch(link) else _code(name)


def _code(value) -> str:
    text = " ".join(str(value).split()).replace("`", "'").replace("|", "\\|")
    return f"`{text}`" if text else ""


def _cell(row: dict, key: str, kind: str) -> str:
    value = row[key]
    if value in ("", None):
        return ""
    if kind == "fns":
        names = ", ".join(_named(name) for name in value[:NAMES])
        return f"{len(value):,}" + (f": {names}" + (", …" if len(value) > NAMES else "") if value else "")
    if kind == "fn":
        return _named(value)
    if kind == "addr":
        return f"`0x{value:08X}`"
    if kind in ("num", "bytes"):
        return f"{value:,}" + (" bytes" if kind == "bytes" else "")
    return _code(value) if kind in ("code", "detail") else _plain(value)


def _sorted(section: dict) -> list[dict]:
    key = section["sort"].lstrip("-")
    if not key:
        return section["rows"]
    def value(row):
        return len(row[key]) if isinstance(row[key], list) else row[key]
    known = [row for row in section["rows"] if value(row) not in ("", None)]
    return sorted(known, key=value, reverse=section["sort"].startswith("-")) + [
        row for row in section["rows"] if value(row) in ("", None)]


def page_text(page: dict) -> str:
    """A generated page's body, without its title."""
    lines = [page["about"]]
    for section in page["sections"]:
        lines += ["", f"## {section['title']}"] + (["", section["about"]] if section["about"] else [])
        if not section["rows"]:
            lines += ["", section["empty"] or "Nothing recorded yet."]
            continue
        rows, columns = _sorted(section), section["columns"]
        # (two columns at least: with one, Markdown has no table)
        lines += ["", "| " + " | ".join(heading for _, heading, _ in columns) + " |", "|" + " --- |" * len(columns)]
        lines += ["| " + " | ".join(_cell(row, key, kind) for key, _, kind in columns) + " |" for row in rows[:ROWS]]
        if left := " ".join(filter(None, [f"{len(rows) - ROWS:,} more are in decompdecomp." if len(rows) > ROWS else "",
                                          section["more"]])):
            lines += ["", left]
        for row in rows[:ROWS]:
            if row.get("c"):
                lines += ["", "```c", row["c"].strip("\n"), "```"]
    return "\n".join(lines).strip()


def generated(net, slug: str) -> list[dict]:
    """The pages made from the project's records, as last built: {"id", "title", "body", "built_at"}. One the game
    has nothing for is left out, but for the subjects every game has: their page says what would fill it. So is one
    whose name a written page took before decompdecomp made a page called that."""
    from . import docs_view
    proj, out = net.project_row(slug, sync=False), []
    taken = {row["slug"] for row in written_docs._pages(net, slug)}
    for name in docs_view.PAGES:
        page = view_cache.load(net, proj, f"docs-{name}")
        if page and name not in taken and not page["unavailable"] and (
                name in docs_view.SUBJECTS or any(section["rows"] for section in page["sections"])):
            out.append({"id": name, "title": page["title"], "body": page_text(page), "built_at": page["built_at"]})
    return out


def refresh(net, slug: str) -> None:
    """Build the generated pages that are missing or a day old."""
    from . import docs_view
    proj = net.project_row(slug, sync=False)
    for name in docs_view.PAGES:
        page = view_cache.load(net, proj, f"docs-{name}")
        if page is None or time.time() - page.get("built_at", 0) > REFRESH_SECONDS:
            try:
                docs_view.build(net, slug, name)
            except Exception:
                # A commit or a publish is waiting for this: a page that can't be built costs only itself.
                log.exception("could not build the Docs page %s of %s", name, slug)


def contents(title: str, written: list[dict], made: list[dict]) -> str:
    """docs/README.md: what GitHub shows for the folder. Each page: {"title", "file", "topic"}."""
    lines = [f"# How {_label(title)} works", "",
             "Written in decompdecomp from the decompiled code. Written pages can be edited here: decompdecomp takes the "
             "change in. This list and the pages from the project's records are made again from the project."]
    for topic, heading in written_docs.TOPICS.items():
        if pages := [page for page in written if page["topic"] == topic]:
            lines += ["", f"## {heading}", ""] + [f"- [{_label(p['title'])}]({p['file']})" for p in pages]
    if made:
        lines += ["", "## From the project's records", ""] + [f"- [{_label(p['title'])}]({p['file']})" for p in made]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------- the public page

def published(net, slug: str) -> list[dict]:
    """Every page as the public progress page draws it: its text as written, and what the names in it are."""
    proj = net.project_row(slug, sync=False)
    store, out = net.project_store(proj["id"]), []
    for row in written_docs._pages(net, slug):
        body, known = written_docs._current(store, row)
        out.append({"id": row["slug"], "title": row["title"], "topic": written_docs.TOPICS.get(row["topic"], ""),
                    "updated": int(row["updated_at"]), "body": body, "pages": {
                        name[5:]: what["title"] for name, what in known.items() if what["kind"] == "page"},
                    "changed": bool(written_docs.changes(store, proj["id"], written_docs._cites(store, row)))})
    return out + [{"id": page["id"], "title": page["title"], "topic": "From the project's records", "updated":
                   int(page["built_at"]), "body": page["body"], "pages": {}, "changed": False} for page in generated(net, slug)]
