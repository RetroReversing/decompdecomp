"""The matched C of a GBA function made ready for a current compiler (consoles/gba/matched).

The C stays the project's own; only what agbcc and clang disagree about is changed, in the build's copy:

- agbcc rounds every struct and union up to a multiple of four bytes (STRUCTURE_SIZE_BOUNDARY is 32 in its thumb.h,
  except for a packed one), so `struct {u8 a;}` is four bytes there and one in clang;
- a variable pinned to a register (`register u32 x asm("r4")`) and a register an empty asm statement lists as
  changed name registers only the ARM has. They steer agbcc's register choice and mean nothing else.

An asm statement with instructions in it can't be C on this computer: `refusal` says so, and the function runs as the
ROM's own code.
"""
from __future__ import annotations

import re

from ....forks.csource import _blank

_AGGREGATE = re.compile(r"\b(struct|union)\b(\s*(?:[A-Za-z_]\w*\s*)?)\{")
_ATTRIBUTES = re.compile(r"\s*(?:__attribute__|__attribute)\s*\(\(")
_PINNED = re.compile(r"\b(?:__asm__|__asm|asm)\s*(?:volatile\s*)?\(\s*\"\s*%?\s*(?:r\d+|sl|fp|ip)\s*\"\s*\)")
_ASM = re.compile(r"\b(?:__asm__|__asm|asm)\s*(?:__volatile__|__volatile|volatile)?\s*\(")
_REGISTER = re.compile(r"\"\s*%?\s*(?:r\d+|sl|fp|ip|lr|sp|cc)\s*\"")


def _closing(text: str, at: int, pair: str) -> int:
    """The index just past the bracket that closes the one at `at`."""
    depth = 0
    for i in range(at, len(text)):
        if text[i] == pair[0]:
            depth += 1
        elif text[i] == pair[1]:
            depth -= 1
            if not depth:
                return i + 1
    return len(text)


def round_structs(text: str) -> str:
    """Every struct and union aligned to four bytes, as agbcc lays them out, except the packed ones."""
    clean, inserts = _blank(text), []
    for m in _AGGREGATE.finditer(clean):
        end = _closing(clean, m.end() - 1, "{}")
        packed = False
        while a := _ATTRIBUTES.match(clean, end):
            close = _closing(clean, clean.index("(", a.start()), "()")
            packed = packed or "packed" in clean[end:close]
            end = close
        if not packed:
            inserts.append(m.end(1))
    for at in reversed(inserts):
        text = text[:at] + " __attribute__((aligned(4)))" + text[at:]
    return text


def _asm_statements(text: str):
    """(start, end) of each asm statement or register pin's parentheses. Strings hold what we read, so only comments
    are gone (the preprocessor's output has none)."""
    for m in _ASM.finditer(text):
        yield m.start(), _closing(text, m.end() - 1, "()")


def portable(text: str) -> str:
    """The preprocessed C with what only the ARM's registers mean taken out."""
    text = _PINNED.sub("", text)
    out, last = [], 0
    for start, end in _asm_statements(text):
        statement = text[start:end]
        parts = statement[:-1].rsplit(":", 1)
        if statement.count(":") >= 3 and _REGISTER.search(parts[1]):  # template : outputs : inputs : clobbers
            kept = [c.strip() for c in parts[1].split(",") if not _REGISTER.fullmatch(c.strip())]
            statement = parts[0] + ":" + ", ".join(kept) + ")"
        out += [text[last:start], statement]
        last = end
    return round_structs("".join(out) + text[last:])


def refusal(text: str) -> str | None:
    """Why this preprocessed C can only run on the ARM (None: it can run here)."""
    for start, end in _asm_statements(text := _PINNED.sub("", text)):
        first = re.search(r"\(\s*((?:\"(?:[^\"\\]|\\.)*\"\s*)*)", text[start:end])
        body = "".join(re.findall(r"\"((?:[^\"\\]|\\.)*)\"", first[1])) if first else "?"
        if body.replace("\\n", "").replace("\\t", "").strip(" ;"):
            return "it has assembly instructions in its C"
    return None
