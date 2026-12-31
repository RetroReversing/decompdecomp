"""Helpers that write mods from their specs (docs/MODDING.md, "Specs"): a task like polishing, started from Start
agents once a mod in the Modding tab has a spec nobody has written it from yet.

A spec is what the user wants the mod to do, in their words (`spec.md` in the mod's folder; mods/common_specs.py has
the common ones per console). A helper claims a mod (claim_mod), gets the spec, the mod's files as they are and what
the spec said when they were written, finds the game's functions the spec is about with the project's reading tools,
writes the mod's C (write_mod_file: every write answers with the tab's checks, and where this computer can compile
the mod, the compiler's verdict), and ends with finish_mod and a summary of what it did and left, or release_mod and
why it couldn't. Either is recorded beside the spec (mods/store.record_spec), so the spec waits again only when the
user changes it or asks for another try; changing the spec is how a mod is modified.

Works in both modes and on every console, as the tab does: what differs (a recompiler to compile against, the
reading tools a mode has) is asked of the console and the project's tool list. Mod helpers see only these tools and
write only the mod they hold. A mod is the user's files, not part of the saved progress, so reads happen inside
`net.progress.view()` (app/data_agents.py says why).
"""

from __future__ import annotations

import difflib
import time

from ..mods import api, store
from ..network import NetworkError
from . import mods

TASK = "mods"
TOOLS = frozenset({"project_info", "claim_mod", "get_mod", "write_mod_file", "write_mod_options",
                   "delete_mod_file", "finish_mod", "release_mod", "list_functions", "get_function", "get_callers", "search_code", "read_file",
                   "get_context", "get_class", "guess_struct", "read_data", "list_polished_globals",
                   "watch_in_emulator", "get_function_trace", "guide"})
REQUIRED = frozenset({"project_info", "claim_mod", "write_mod_file", "finish_mod", "release_mod"})
WRITES = frozenset({"write_mod_file", "write_mod_options", "delete_mod_file", "finish_mod", "release_mod"})
LEASE = 1800  # seconds a claim lasts without a write
SHOWN = 24_000  # characters of a mod's own files a brief shows; a longer mod is read with get_mod
PROMPT = (
    "You are a decompdecomp helper writing mods for {title}, a game the user owns, from specs the user wrote. A mod "
    "is a few C files that replace the game's functions or run code around them, written with N64Recomp's mod API "
    "({console} games use the same API here); the game's code is private: never publish it.\n"
    "Loop: claim_mod() gives you a mod: its spec (what the user wants), its files as they are, and what the checks "
    "say. Read guide(\"mods\") once. Then find the game's functions the spec is about: list_functions and "
    "get_function show the project's functions and their C, get_callers who calls one{more}. Work from what the "
    "game's code does, not from what such games usually do: confirm each function you change by reading it. "
    "Write the mod with write_mod_file(mod, name, source): each write answers with the checks ({checked}), so fix "
    "what they say and write again. A hook needs the function's C in the project (matched); a function without it "
    "can only be replaced whole with RECOMP_PATCH. What the user may want to change is an option "
    "(write_mod_options), not a #define. Keep the mod small and say in comments what each change is "
    "for.\n"
    "When the checks pass and the mod does what the spec asks, finish_mod(mod, summary): the summary is for the "
    "user, in plain sentences: what the mod changes (which functions, how), and what the spec asked for that it "
    "does not do yet. If the spec can't be met from this project (the functions it needs aren't found or have no C, "
    "or the game doesn't work the way the spec assumes), release_mod(mod, note) with what you found and what would "
    "unblock it; never finish a mod that doesn't do what its spec's \"Done when\" says. You can't run the game: say "
    "in the summary that the mod is untested in play. Then claim the next; when claim_mod says nothing is left, end "
    "the session."
)


def _project(net, slug):
    return net.project_row(slug, sync=False)


def waiting(net, proj) -> list[str]:
    """The mods whose spec a helper has yet to write them from, in id order."""
    folder = mods.root(net, proj)
    out = []
    for mod_id in store.ids(folder):
        record = store.read(folder, mod_id)
        if not record["problem"] and store.spec_waiting(record):
            out.append(mod_id)
    return out


def left(net, slug) -> int:
    with net.progress.view():
        return len(waiting(net, _project(net, slug)))


def configure(net, slug, options, count):
    if options.get("task") != TASK:
        return options
    if not left(net, slug):
        raise ValueError("No mod has a spec waiting to be written: in the Modding tab, say what a mod should do in "
                         "its spec (or start one from a common spec), then start the helper.")
    return options


def bind(net, session, agent):
    if session.options.get("task") == TASK:
        net.__dict__.setdefault("_mod_agents", {})[agent.id] = session


def scope(net, agent):
    return getattr(net, "_mod_agents", {}).get(agent.id) if agent is not None else None


def _claims(net) -> dict:
    """(project id, mod id) -> (agent id, when the lease ends). In memory: a restart frees every mod, and a claim
    protects nothing but two helpers writing one mod's files at once."""
    return net.__dict__.setdefault("_mod_claims", {})


def holder(net, proj, mod_id: str) -> int | None:
    held = _claims(net).get((proj["id"], mod_id))
    return held[0] if held and held[1] > time.time() else None


def being_written(net, proj) -> set[str]:
    now = time.time()
    return {mod_id for (pid, mod_id), (_, until) in _claims(net).items() if pid == proj["id"] and until > now}


def _hold(net, proj, agent, mod_id: str) -> None:
    claims = _claims(net)
    for key in [k for k, (who, _) in claims.items() if who == agent.id and k != (proj["id"], mod_id)]:
        del claims[key]
    claims[(proj["id"], mod_id)] = (agent.id, time.time() + LEASE)


def guard(net, agent, slug, name, args):
    """Keep mod helpers to their tools, and their writes to the mod they hold."""
    if not scope(net, agent):
        return
    if name not in TOOLS:
        raise NetworkError(f"Mod helpers write mods from their specs: {name} isn't one of their tools.")
    if name in WRITES:
        with net.progress.view():
            proj = _project(net, slug)
        if holder(net, proj, str(args.get("mod", ""))) != agent.id:
            raise NetworkError("Claim this mod first (claim_mod), then write it.")


def claim(net, agent, slug, mod: str = "") -> str:
    """Give the helper a mod: the one it names, or the next whose spec waits and nobody holds. Holding one, it gets
    that back."""
    with net.progress.view():
        proj = _project(net, slug)
        order = waiting(net, proj)
        if mod:
            if mod not in order:
                raise NetworkError(f"`{mod}` has no spec waiting to be written: claim_mod() gives the next.")
            wanted = [mod]
        else:
            wanted = [m for m in order if holder(net, proj, m) == agent.id] or order
        name = next((m for m in wanted if holder(net, proj, m) in (None, agent.id)), None)
        if name is None:
            return ("Another helper holds that mod." if mod else
                    "Nothing is left to claim: every spec is written or held by another helper. End the session.")
        _hold(net, proj, agent, name)
        return f"Claimed {name} ({len(order)} spec{'s' * (len(order) != 1)} waiting).\n" + brief(net, proj, name)


def _files(record: dict, limit: int = SHOWN) -> str:
    parts, used = [], 0
    for sub, files in record["files"].items():
        for name, text in files.items():
            if used + len(text) > limit:
                parts.append(f"{sub}/{name}: {len(text):,} characters, not shown (get_mod shows one file: "
                             f"get_mod(mod, name=\"{name}\"))")
                continue
            used += len(text)
            parts.append(f"{sub}/{name}:\n```c\n{text.rstrip()}\n```")
    return "\n".join(parts) or "(no files yet)"


def checked(net, proj, mod_id: str) -> tuple[bool, str]:
    """The tab's checks on the mod and, where this computer can, a compile: (whether all pass, what they say)."""
    record = store.read(mods.root(net, proj), mod_id)
    problems = mods.checks(net, proj, mod_id)
    uses = [use for text in record["files"]["src"].values() for use in api.scan(text)[0]]
    changes = [use for use in uses if use.kind in ("patch", "hook", "hook_return")]
    lines = []
    if problems:
        lines.append("Checks: " + f"{len(problems)} problem{'s' * (len(problems) != 1)} (a mod with one is left out of "
                     "a build whole):\n" + "\n".join(f"- {p}" for p in problems))
    else:
        lines.append(f"Checks pass: {len(changes)} change{'s' * (len(changes) != 1)} to the game"
                     + (" (" + ", ".join(sorted({f'{u.kind} {u.target or u.function}' for u in changes})[:12]) + ")"
                        if changes else ": the mod does nothing yet") + ".")
    verdict = mods.compiles(net, proj, mod_id) if not problems and record["files"]["src"] else None
    if verdict:
        lines.append("It does not compile for the recompiler's mod loader:\n" + verdict[-3000:])
    elif verdict == "":
        lines.append("It compiles for the recompiler's mod loader.")
    elif not problems:
        lines.append("Nothing on this computer compiles the mod, so only the checks above were run: read your C "
                     "twice.")
    return not problems and not verdict and bool(changes), "\n".join(lines)


def brief(net, proj, mod_id: str) -> str:
    """What a helper needs to write the mod: its spec, what the spec said when the mod was last written, the mod's
    files, and the checks."""
    record = store.read(mods.root(net, proj), mod_id)
    manifest, written = record["manifest"], record["written"]
    out = [f"The mod {mod_id} ({manifest.display_name or mod_id}). Its spec, what the user wants it to do:\n"
           f"<spec>\n{record['spec'].strip()}\n</spec>"]
    if written is not None:
        was = "written from" if written["state"] == "written" else "given up on with"
        changed = "\n".join(difflib.unified_diff(written["spec"].strip().splitlines(), record["spec"].strip().splitlines(),
                                                 "the spec then", "the spec now", lineterm="", n=1))
        out.append(f"It was {was} {'an earlier spec' if changed else 'this spec'}"
                   + (f" by {written['by']}" if written["by"] else "") + ". What that helper said:\n"
                   f"{written['summary'] or '(nothing)'}\n"
                   + (f"What the user changed in the spec since:\n```diff\n{changed[:6000]}\n```\n"
                      "Change the mod to meet the spec as it is now; keep what still serves it."
                      if changed else "The user asked for another try at the same spec."))
    if manifest.options:
        out.append("Its options now (what the player can change without a rebuild):\n```toml\n"
                   + "\n".join(o.toml() for o in manifest.options).rstrip() + "\n```")
    out.append("Its files now:\n" + _files(record))
    out.append(checked(net, proj, mod_id)[1])
    return "\n\n".join(out)


def get(net, slug, mod: str, name: str = "") -> str:
    with net.progress.view():
        proj = _project(net, slug)
        record = store.read(mods.root(net, proj), mod)
        if name:
            for sub, files in record["files"].items():
                if name in files:
                    return f"{sub}/{name}:\n```c\n{files[name].rstrip()}\n```"
            raise NetworkError(f"{mod} has no file called {name}")
        return brief(net, proj, mod)


def _worked(net, proj, agent, kind: str, detail: str) -> None:
    """A write counts as the session's work (the agent's card, and whether a session got anywhere)."""
    with net.project_store(proj["id"]).tx() as db:
        net._event(db, proj["id"], agent.id, kind, detail)


def write(net, agent, slug, mod: str, name: str, source: str, folder: str = "") -> str:
    """Write one of the mod's files (C in src/, a header in include/), then say what the checks make of the mod."""
    with net.progress.view():
        proj = _project(net, slug)
        folder = folder or ("include" if name.endswith(".h") else "src")
        store.write_file(mods.root(net, proj), mod, folder, name, source if source.endswith("\n") else source + "\n")
        _hold(net, proj, agent, mod)
        _worked(net, proj, agent, "mod_write", f"{mod}/{folder}/{name}")
        return f"Wrote {mod}/{folder}/{name}.\n" + checked(net, proj, mod)[1]


def declare(net, agent, slug, mod: str, options: str) -> str:
    """Set the mod's options, all of them, from their tables, then say what the checks make of the mod."""
    with net.progress.view():
        proj = _project(net, slug)
        mods.declare(net, proj, mod, options)
        _hold(net, proj, agent, mod)
        _worked(net, proj, agent, "mod_write", f"{mod}/mod.toml options")
        return f"Set {mod}'s options.\n" + checked(net, proj, mod)[1]


def delete(net, agent, slug, mod: str, name: str, folder: str = "") -> str:
    with net.progress.view():
        proj = _project(net, slug)
        folder = folder or ("include" if name.endswith(".h") else "src")
        store.delete_file(mods.root(net, proj), mod, folder, name)
        _hold(net, proj, agent, mod)
        return f"Deleted {mod}/{folder}/{name}.\n" + checked(net, proj, mod)[1]


def finish(net, agent, slug, mod: str, summary: str) -> str:
    """Record that the mod is written from its spec as it is now. Refused while a check fails or it changes nothing."""
    if len(summary.strip()) < 40:
        raise NetworkError("finish_mod needs a summary for the user: what the mod changes in the game (which "
                           "functions, how) and what the spec asked for that it doesn't do yet.")
    with net.progress.view():
        proj = _project(net, slug)
        ok, said = checked(net, proj, mod)
        if not ok:
            return ("Not finished: a mod is finished when its checks pass, it compiles where that can be told, and it "
                    "changes something in the game.\n" + said + "\nFix it, or release_mod(mod, note) with what "
                    "stops you.")
        store.record_spec(mods.root(net, proj), mod, "written", summary.strip(), agent.name, time.time())
        _claims(net).pop((proj["id"], mod), None)
        _worked(net, proj, agent, "mod_written", mod)
    return f"{mod} is written from its spec. The user turns it on in the Modding tab. claim_mod() for the next."


def release(net, agent, slug, mod: str, note: str) -> str:
    """Give the mod back with what was found. Its spec waits again only when the user changes it or asks for
    another try, so the next claim is another mod."""
    if len(note.strip()) < 40:
        raise NetworkError("release_mod needs a note for the user: what you found, and what would unblock the spec "
                           "(a function to match first, a spec that fits how the game works).")
    with net.progress.view():
        proj = _project(net, slug)
        store.record_spec(mods.root(net, proj), mod, "gave_up", note.strip(), agent.name, time.time())
        _claims(net).pop((proj["id"], mod), None)
        _worked(net, proj, agent, "mod_released", mod)
    return f"Released {mod}. claim_mod() for the next."


def prompt(net, session) -> str:
    from .agent_startup import project_facts
    from .tools import project_tools

    with net.progress.view():
        proj = _project(net, session.slug)
        console, offered = net.console(proj), set(project_tools(net, session.slug))
        compiled = mods.capabilities(net, proj)["build"]
    more = "".join(f", {tool} {what}" for tool, what in (
        ("search_code", "searches the project's source"), ("list_polished_globals", "lists the named RAM globals"),
        ("read_data", "reads the game's data"),
        ("watch_in_emulator", "shows which code writes an address and what a function is called with, on the user's ROM"))
        if tool in offered)
    title = project_facts(net, session.slug).get("title") or session.slug
    text = PROMPT.format(title=title, console=console.name, more=more,
                         checked="every API use against the project's functions"
                                 + (", and a compile for the recompiler's mod loader" if compiled else ""))
    if wish := net.instructions(session.slug):
        text += f"\nThe user's instructions for this project (they come first):\n{wish}\n"
    return text
