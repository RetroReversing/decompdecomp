"""The writer: a helper the user starts from the Docs tab that turns the facts they kept into pages.

Matching helpers propose facts one at a time (doc_facts.py); a page is what somebody reads. The writer takes the kept
facts that are on no page yet in batches (facts_to_write), reads the code they cite, and writes or extends pages with
write_doc, naming the facts each page now says. The app checks that the page links code each of those facts cites, so a
fact can't be ticked off by a page that has nothing to do with it. A fact that belongs on no page, or that the code
contradicts, is left off with a reason the user reads (leave_facts_off).

Facts nobody reviewed and facts whose code changed wait for the user, not for the writer. One writer per project: two
would each write a page about the same thing. Works in both modes and on every console: it only reads code and writes
the project's database.
"""

from __future__ import annotations

from ..network import NetworkError
from . import doc_facts, written_docs

TASK = "docs"
TOOLS = frozenset({"project_info", "facts_to_write", "leave_facts_off", "write_doc", "docs", "search_docs", "list_functions",
                   "get_function", "get_assembly", "get_callers", "get_context", "get_class", "guess_struct", "read_data",
                   "read_file", "search_code", "guide"})
REQUIRED = frozenset({"project_info", "facts_to_write", "leave_facts_off", "write_doc", "docs"})
BATCH = 20
PROMPT = (
    "You are a decompdecomp helper writing the Docs pages of {title}, a game the user owns: they explain to people how "
    "the game works. The game's code is private: never publish it.\n"
    "Loop: facts_to_write() gives you a batch of facts the user kept, each with what it rests on, and the pages there "
    "are. Group the facts that explain one thing together. For each group read the code they cite (get_function), then "
    "write or extend one page with write_doc, passing in facts the numbers the page now says. Prefer extending a page "
    "to starting one: read it first with docs(page=...), send its whole new text, and keep what it says.\n"
    "A page explains one thing (a mechanic, a file format, a system) to somebody who has not read the code: what it "
    "does, then how, with the real values, and [[function_or_global]] links on what each part rests on. Plain "
    "sentences, short sections, no introduction or summary that adds nothing. Say only what the facts and the code you "
    "read show. A fact that is a guess stays one on the page (\"probably\", and why); never fill a gap with what such "
    "games usually do.\n"
    "A fact the code contradicts, or too small or odd for any page: leave_facts_off(facts, why). The user reads why.\n"
    "Do up to {count} batches, then end; when facts_to_write says nothing is left, end the session."
)


def left(net, slug: str) -> int:
    return len(doc_facts.unwritten(net, slug))


def configure(net, slug, options, count, sessions=()):
    """`sessions`: the manager's helpers. A writer started a moment ago is among them before it is bound to an agent."""
    from .agents import LIVE
    if options.get("task") != TASK:
        return options
    if count != 1:
        raise ValueError("Start one writer: two would write the same pages.")
    if live := next((s for s in sessions if s.slug == slug and s.options.get("task") == TASK and s.state in LIVE), None):
        raise ValueError(f"{live.label} is already writing this project's pages.")
    if not left(net, slug):
        raise ValueError("There are no kept facts waiting for a page. Keep some under Docs, Facts from agents.")
    return options


def bind(net, session, agent):
    if session.options.get("task") == TASK:
        net.__dict__.setdefault("_docs_writers", {})[agent.id] = session


def scope(net, agent):
    return getattr(net, "_docs_writers", {}).get(agent.id) if agent is not None else None


def guard(net, agent, slug, name, args):
    if scope(net, agent) and name not in TOOLS:
        raise NetworkError(f"The writer turns facts into Docs pages: {name} isn't one of its tools.")


def facts_to_write(net, slug: str, limit: int = BATCH) -> str:
    """A batch of kept facts on no page yet, those about neighbouring code together, and the pages there are."""
    waiting = doc_facts.unwritten(net, slug)
    if not waiting:
        return "Nothing left: every kept fact is on a page. End the session."
    pages = written_docs.listing(net, slug)
    known = {page["id"] for page in pages}
    batch = waiting[:max(1, min(int(limit or BATCH), 50))]
    lines = [f"{len(waiting)} kept facts are on no page yet; here are {len(batch)}."]
    for fact in batch:
        lines += [f"{doc_facts.line(fact)}" + (f" (proposed for page {fact['page']})" if fact["page"] in known else ""),
                  f"  Shown by: {fact['evidence']}"]
    lines += ["", "Written pages:", *([f"- {page['id']}: {page['title']}" for page in pages] or ["None yet."]), "",
              'Write them up with write_doc(title, text, topic, facts="3, 5"), or leave_facts_off(facts="4", why=...).']
    return "\n".join(lines)


def prompt(net, session) -> str:
    from .agent_startup import project_facts
    title = project_facts(net, session.slug).get("title") or session.slug
    text = PROMPT.format(title=title, count=session.options.get("per_session", 8))
    if wish := net.instructions(session.slug):
        text += f"\nThe user's instructions for this project (they come first):\n{wish}\n"
    return text
