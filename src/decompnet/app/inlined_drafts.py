"""A machine draft that calls the matched functions the compiler inlined, instead of spelling them out.

m2c writes an inlined function as the arithmetic and stores it became, twice when it was called twice, in the order the
scheduler left. When the function is matched in the same game its C is known: arch/arm_inlined.py finds the copies in the
target's assembly and puts a call in their place, m2c drafts that, and the matched C goes above the draft as a `static
inline` function under a name of its own (a cheat device's shuffle, two random numbers inlined in its loop: a draft of 8865
that no repair moved, exact after ordinary edits once it called them).

A function's draft is made again when a function inlined in it is matched later: the key (engine/briefs.py, `_draft_plan`)
names those found. MIPS games have twin_inlined.py, which works on the saved C. Not for project mode: a DS project's
functions have no stored assembly to search (ROADMAP).
"""
from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from collections import OrderedDict

from .. import seeds
from ..arch import arm_inlined
from ..forks import csource

LONGEST = 400     # instructions of a matched function looked for
FRESH = 15        # seconds the list of matched functions is good for: one pass asks for every open function
PROJECTS = 2
_CACHE: OrderedDict = OrderedDict()  # project -> _Game
_LOCK = threading.Lock()
_WORD_TYPES = {"int", "long", "short", "char", "unsigned", "signed", "float", "const", "volatile", "register", "s32", "u32",
               "s16", "u16", "s8", "u8", "f32", "vs32", "vu32", "vs16", "vu16", "vs8", "vu8", "bool", "bool32", "bool16", "bool8"}
_NAME = r"[A-Za-z_]\w*"


class _Game:
    def __init__(self):
        self.lock, self.finder = threading.Lock(), arm_inlined.Finder()
        self.donors: dict[int, arm_inlined.Donor | None] = {}
        self.matched, self.at = frozenset(), 0.0
        self.looked: dict[int, tuple[str, frozenset, tuple[int, ...]]] = {}  # {function: (its assembly, the donors tried, those in it)}


def signature(source: str, name: str) -> tuple[int, bool, str] | None:
    """(arguments, whether it returns something, a prototype m2c reads without the game's types) of a function whose
    arguments and result are each one register; None for any other."""
    span = csource.find(source, name)
    head = span and re.match(rf"([\w\s*]*?)\b{re.escape(name)}\s*\(([^(){{}}]*)\)\s*\{{", re.sub(r"/\*.*?\*/|//[^\n]*", " ", source[span[0]:span[1]], flags=re.S))
    if not head:
        return None

    def plain(kind: str) -> str | None:
        words = re.findall(_NAME, kind)
        if "*" in kind:
            return "void *"
        return "s32" if words and set(words) <= _WORD_TYPES and words.count("long") < 2 else None

    kinds = []
    for parameter in head[2].split(","):
        if parameter.strip() in ("", "void"):
            continue
        kind = plain(re.sub(rf"{_NAME}\s*(?:\[[^\]]*\])?\s*$", "", parameter.strip()) + ("*" if "[" in parameter else ""))
        if kind is None:
            return None
        kinds.append(kind)
    returned = re.sub(r"\b(?:static|inline|__inline__|__inline|extern)\b", " ", head[1])
    result = "void" if returned.split() == ["void"] else plain(returned)
    if result is None or len(kinds) > 4:
        return None
    return len(kinds), result != "void", f"{result} {name}({', '.join(kinds) or 'void'});"


def _game(store, proj) -> _Game:
    with _LOCK:
        game = _CACHE.setdefault((id(store), proj["id"]), _Game())
        _CACHE.move_to_end((id(store), proj["id"]))
        while len(_CACHE) > PROJECTS:
            _CACHE.popitem(last=False)
    return game


def _read(store, proj, game: _Game) -> None:
    """The game's matched functions: only those matched since the last look are read."""
    if time.monotonic() - game.at < FRESH and game.at:
        return
    rows = store.all("SELECT id FROM main.functions WHERE project_id=? AND status='matched' AND n_insns BETWEEN ? AND ?",
                     proj["id"], arm_inlined.SHORTEST, LONGEST)
    matched = frozenset(row["id"] for row in rows)
    new = sorted(matched - game.donors.keys())
    for start in range(0, len(new), 500):
        some = new[start:start + 500]
        for row in store.all(f"SELECT id,name,asm FROM functions WHERE id IN ({','.join('?' * len(some))})", *some):
            game.donors[row["id"]] = None
            if not row["asm"] or not arm_inlined.straight(row["asm"]):
                continue
            source = store.one("SELECT matched_source FROM functions WHERE id=?", row["id"])["matched_source"]
            if made := signature(source or "", row["name"]):
                donor = arm_inlined.Donor(row["name"], row["asm"], made[0], made[1])
                game.donors[row["id"]] = donor if game.finder.source(donor).usable else None
    for gone in game.donors.keys() - matched:
        del game.donors[gone]
    game.matched, game.at = frozenset(k for k, donor in game.donors.items() if donor), time.monotonic()


def held(net, proj, fn) -> list:
    """[matched function row] the open function holds a copy of, by name."""
    if proj["arch"] != "arm" or not fn["asm"]:
        return []
    store = net.project_store(proj["id"])
    game = _game(store, proj)
    with game.lock:
        _read(store, proj, game)
        text = hashlib.sha1(fn["asm"].encode()).hexdigest()
        before = game.looked.get(fn["id"])
        tried, found = (before[1], before[2]) if before and before[0] == text else (frozenset(), ())
        if new := game.matched - tried - {fn["id"]}:
            _, counts = game.finder.with_calls(fn["asm"], [game.donors[k] for k in sorted(new)])
            found = (*found, *(k for k in sorted(new) if game.donors[k].name in counts))
        found = tuple(k for k in found if k in game.matched)
        game.looked[fn["id"]] = (text, game.matched, found)
    rows = [store.one("SELECT * FROM functions WHERE id=? AND status='matched'", k) for k in found]
    return sorted((row for row in rows if row and row["matched_source"]), key=lambda row: row["name"])


def mark(rows) -> list:
    """What a draft's key says of them."""
    return ["inlined neighbours", [(row["name"], hashlib.sha1(row["matched_source"].encode()).hexdigest()) for row in rows]]


def draft(net, proj, fn, rows, target_asm: str, header: str, generate) -> str | None:
    """The draft with the copies of `rows` called and their C above it, or None. `generate(asm, declarations)` runs m2c."""
    from .twin_inlined import helper, once
    donors, prototypes = [], {}
    for row in rows:
        if made := signature(row["matched_source"], row["name"]):
            donors.append(arm_inlined.Donor(row["name"], net._asm_text(row, proj), made[0], made[1]))
            prototypes[row["name"]] = made[2]
    asm, counts = arm_inlined.Finder().with_calls(target_asm, donors)
    if not counts:
        return None
    try:
        body = generate(asm, "\n".join(prototypes[name] for name in counts))
    except seeds.DraftError:
        return None
    if not body:
        return None
    above, notes = "", []
    for row in rows:
        name = row["name"]
        if name not in counts:
            continue
        body = re.sub(rf"^[A-Za-z_][\w \t*]*\b{re.escape(name)}\s*\([^;{{}}]*\)\s*;.*\n", "", body, flags=re.M)
        made = helper(row["matched_source"], name, set(re.findall(_NAME, above + body + header)))
        if not made or not re.search(rf"\b{re.escape(name)}\s*\(", body) or _defined(made[0]) & _defined(above + body):
            return None
        body = re.sub(rf"\b{re.escape(name)}(?=\s*\()", made[1], body)
        whole = above + body
        copied, whole = once(made[0], whole, fn["name"], header)
        above, body = copied.rstrip("\n") + "\n\n", whole
        times = "" if counts[name] == 1 else f" {counts[name]} times"
        notes.append(f"/* {name} is matched and inlined here{times}: {made[1]} is its C */\n")
    logging.getLogger("decompdecomp").info("draft of %s calls %s", fn["name"], ", ".join(sorted(counts)))
    return "".join(notes) + above + body


def _defined(source: str) -> set[str]:
    return {m[1] for m in re.finditer(rf"^[A-Za-z_][\w \t*]*?\b({_NAME})\s*\([^;{{}}]*\)\s*\{{", source, re.M)}
