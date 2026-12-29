"""The writer: a helper the user starts from the Docs tab that turns the facts they kept into pages.

Matching helpers propose facts one at a time (doc_facts.py); a page is what somebody reads. The writer takes the kept
facts that are on no page yet in batches (facts_to_write), reads the code they cite, and writes or extends pages with
write_doc, naming the facts each page now says. The app checks that the page links code each of those facts cites, so a
fact can't be ticked off by a page that has nothing to do with it. A fact that belongs on no page, or that the code
contradicts, is left off with a reason the user reads (leave_facts_off).

It also goes over the pages marked for another look because code they cite changed (pages_to_check): it reads that code,
corrects the page where it is wrong now, and clears the mark with page_checked, saying what the code does now. Pages only
the user changes, and marked facts, stay the user's to check.

When the user asks for it (the `draft_pages` option), it first drafts a page for each main part of the game and an
overview from what is already known: descriptions, folders and calls (docs_outline.py). Never unasked: a start to write up
two facts shouldn't turn into ten pages.

Facts nobody reviewed and facts whose code changed wait for the user, not for the writer. One writer per project: two
would each write a page about the same thing. Works in both modes and on every console: it only reads code and writes
the project's database.
"""

from __future__ import annotations

from ..network import NetworkError
from . import doc_facts, docs_outline, written_docs

TASK = "docs"
TOOLS = frozenset({"project_info", "facts_to_write", "leave_facts_off", "pages_to_check", "page_checked", "parts_to_write",
                   "write_doc", "docs",
                   "search_docs", "list_functions",
                   "get_function", "get_assembly", "get_callers", "get_context", "get_class", "guess_struct", "read_data",
                   "read_file", "search_code", "guide"})
REQUIRED = frozenset({"project_info", "facts_to_write", "leave_facts_off", "pages_to_check", "page_checked",
                      "parts_to_write", "write_doc", "docs"})
BATCH = 20
PROMPT = (
    "You are a decompdecomp helper writing the Docs pages of {title}, a game the user owns: they explain to people how "
    "the game works. The game's code is private: never publish it.\n"
    "First the pages marked for another look: pages_to_check() lists them with the code that changed since they were "
    "written. For each, read the page (docs(page=...)) and that code as it is now. Correct what is wrong now with "
    "write_doc, then page_checked(page, why): why says what each changed function does now and whether the page had to "
    "change. A page that still holds needs only page_checked.\n"
    "{draft}Then loop: facts_to_write() gives you a batch of facts the user kept, each with what it rests on, and the pages there "
    "are. Group the facts that explain one thing together. For each group read the code they cite (get_function), then "
    "write or extend one page with write_doc, passing in facts the numbers the page now says. Prefer extending a page "
    "to starting one: read it first with docs(page=...), send its whole new text, and keep what it says.\n"
    "A page explains one thing (a mechanic, a file format, a system) to somebody who has not read the code: what it "
    "does, then how, with the real values, and [[function_or_global]] links on what each part rests on. Plain "
    "sentences, short sections, no introduction or summary that adds nothing. Say only what the facts and the code you "
    "read show. A fact that is a guess stays one on the page (\"probably\", and why); never fill a gap with what such "
    "games usually do.\n"
    "{diagrams}"
    "A fact the code contradicts, or too small or odd for any page: leave_facts_off(facts, why). The user reads why.\n"
    "Do up to {count} batches, then end; when {lists} are empty, end the session."
)
# (Mermaid's own reading errors come mostly from unquoted labels; the names in a diagram aren't links, so they'd go stale)
DIAGRAMS = (
    "Draw what a picture shows better than sentences, as a ```mermaid block, which the Docs tab draws: flowchart TD for "
    "the order things happen in, a decision or how systems feed each other, stateDiagram-v2 for states and what moves "
    "between them, sequenceDiagram for threads, tasks or chips passing messages, classDiagram for structs that point at "
    "each other. One idea per diagram, at most about 12 boxes, short labels that say what happens, every flowchart label "
    "in quotes (step[\"Read input (30 Hz)\"]), no colours or styles of your own and no [[links]] inside: link the "
    "functions in the text around it, which has to make sense without the picture. A diagram shows only what the code "
    "you read shows, like the text. A page with nothing to draw has none.\n"
)
DRAFT = (
    "Then draft the pages the game lacks. Loop: parts_to_write() gives you the game's main parts and what is known about "
    "the next one without a page. Read its main functions (get_function, get_callers or the source files) before you "
    "write: a description is a lead, not proof. Then write_doc one page: open with a paragraph on what the part does in "
    "the game, then how it works, with the real values, states and structs, then a table of its key functions and what "
    "each does. Nearly every part has something to draw: its flow, its states or its data. Say near the top what rests on matched C, and mark what is only inferred from names, descriptions or "
    "code that isn't matched. Leave out what you didn't find out instead of filling it in. The overview comes last; each "
    "page or the overview counts as one batch. The project's repository may have docs of its own (docs() lists them): "
    "they are other people's words about the game, to check against the code and to credit, never to copy.\n"
)



def left(net, slug: str, draft: bool = False) -> int:
    return (len(doc_facts.unwritten(net, slug)) + len(written_docs.to_check(net, slug))
            + (docs_outline.left(net, slug) if draft else 0))


def configure(net, slug, options, count, sessions=()):
    """`sessions`: the manager's helpers. A writer started a moment ago is among them before it is bound to an agent."""
    from .agents import LIVE
    if options.get("task") != TASK:
        return options
    if count != 1:
        raise ValueError("Start one writer: two would write the same pages.")
    if live := next((s for s in sessions if s.slug == slug and s.options.get("task") == TASK and s.state in LIVE), None):
        raise ValueError(f"{live.label} is already writing this project's pages.")
    if type(options.get("draft_pages", False)) is not bool:
        raise ValueError("Drafting pages must be true or false.")
    if not left(net, slug, options.get("draft_pages", False)):
        if options.get("draft_pages"):
            raise ValueError("The writer has nothing to draft: the game's main parts have their pages, or too few of its functions "
                             "have a name or a description yet. Polishing agents write those.")
        if docs_outline.left(net, slug):
            raise ValueError("No kept fact or marked page waits for the writer. It can draft pages from what is already "
                             "known about the game: tick Draft pages from what is known.")
        raise ValueError("The writer has nothing to do: no kept fact waits for a page (keep some under Docs, Facts from "
                         "agents), and no page agents may change is marked for another look.")
    return options


def bind(net, session, agent):
    if session.options.get("task") == TASK:
        net.__dict__.setdefault("_docs_writers", {})[agent.id] = session


def scope(net, agent):
    return getattr(net, "_docs_writers", {}).get(agent.id) if agent is not None else None


def guard(net, agent, slug, name, args):
    if scope(net, agent) and name not in TOOLS:
        raise NetworkError(f"The writer works on Docs pages: {name} isn't one of its tools.")


def facts_to_write(net, slug: str, limit: int = BATCH) -> str:
    """A batch of kept facts on no page yet, those about neighbouring code together, and the pages there are."""
    waiting = doc_facts.unwritten(net, slug)
    if not waiting:
        marked = len(written_docs.to_check(net, slug))
        return "Every kept fact is on a page. " + (f"{marked} marked pages are left: pages_to_check()." if marked
                                                   else "Nothing left: end the session.")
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


def parts_to_write(net, agent, slug: str) -> str:
    """The next page to draft (docs_outline.py), for a writer the user asked for drafts."""
    session = scope(net, agent)
    if session is not None and not session.options.get("draft_pages"):
        raise NetworkError("The user didn't ask this writer for drafts: only kept facts and marked pages. Go on with facts_to_write().")
    return docs_outline.next_part(net, slug)


def pages_to_check(net, slug: str) -> str:
    """The marked pages the writer may go over, each with what happened to the code it cites."""
    pages = written_docs.to_check(net, slug)
    if not pages:
        return "No page is marked for another look. Go on with facts_to_write()."
    lines = [f"{len(pages)} pages are marked for another look; here are {len(pages[:BATCH])}."]
    lines += [f"- {page['id']}: {page['title']}: {'; '.join(written_docs.read(net, slug, page['id'])['changed'])}" for page in pages[:BATCH]]
    return "\n".join(lines)


def prompt(net, session) -> str:
    from .agent_startup import project_facts
    title = project_facts(net, session.slug).get("title") or session.slug
    draft = session.options.get("draft_pages", False)
    text = PROMPT.format(title=title, count=session.options.get("per_session", 8), draft=DRAFT if draft else "", diagrams=DIAGRAMS,
                         lists="all three lists" if draft else "both lists")
    if wish := net.instructions(session.slug):
        text += f"\nThe user's instructions for this project (they come first):\n{wish}\n"
    return text
