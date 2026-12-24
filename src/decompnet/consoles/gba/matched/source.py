"""The matched C of a GBA function made ready for a current compiler (consoles/gba/matched).

The C stays the project's own; only what agbcc and clang disagree about is changed, in the build's copy:

- agbcc rounds every struct and union up to a multiple of four bytes (STRUCTURE_SIZE_BOUNDARY is 32 in its thumb.h,
  except for a packed one), so `struct {u8 a;}` is four bytes there and one in clang;
- a variable pinned to a register (`register u32 x asm("r4")`) and a register an empty asm statement lists as
  changed name registers only the ARM has. They steer agbcc's register choice and mean nothing else;
- agbcc, as GCC did then, takes a cast as something to assign to (`(u8 *)p += 4`, `*((u16 *)p)++ = v`). For a cast to
  the operand's own size that is the operand's bytes seen as the other type, and that is what is written here
  (`lvalue_casts`, from clang's own diagnostics, which say where each one is).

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
_LONG_DOUBLE = re.compile(r"\blong\s+double\b")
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
    text = _LONG_DOUBLE.sub("double", _PINNED.sub("", text))  # the ARM's is a double; wasm32's is twice that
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


_LVALUE_CAST = re.compile(r":\d+:\d+:\{(\d+):(\d+)-(\d+):(\d+)\}[^\n]*?: error: assignment to cast is illegal")
_REGISTER_WORD = re.compile(r"\bregister\b ?")


def _as_lvalue(expression: str) -> str | None:
    """An assigned-to cast as C has it now: `(T) x` -> the object x seen as a T, refused by the compiler (an array of
    negative size) unless both are the same size and neither is a floating value. None: it can't be read."""
    def bare(e: str) -> str:
        e = e.strip()
        while e.startswith("(") and _closing(e, 0, "()") == len(e):
            e = e[1:-1].strip()
        return e

    rest, casts = bare(expression), []
    while rest.startswith("("):
        end = _closing(rest, 0, "()")
        after = rest[end:].lstrip()
        if not after or after.startswith(("[", ".", "->", "++", "--")):
            break
        casts.append(rest[1:end - 1].strip())
        rest = bare(after)
    if not casts or not rest:
        return None
    checks = [f"sizeof(__typeof__({t})) == sizeof({rest}) && __builtin_classify_type((__typeof__({t}))0) != 8" for t in casts]
    checks.append(f"__builtin_classify_type({rest}) != 8")
    return (f"(*((void)sizeof(char[({' && '.join(checks)}) ? 1 : -1]), "
            f"(__typeof__({casts[0]}) *)&({rest})))")


def lvalue_casts(text: str, diagnostics: str) -> str | None:
    """`text` with the assigned-to casts clang refused in `diagnostics` (-fdiagnostics-print-source-range-info)
    rewritten; None when it names none, or one that can't be rewritten."""
    lines = [line.encode() for line in text.split("\n")]
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)
    data = b"\n".join(lines)
    spans = sorted({(starts[int(a) - 1] + int(b) - 1, starts[int(c) - 1] + int(d) - 1)
                    for a, b, c, d in _LVALUE_CAST.findall(diagnostics)})
    end = len(data) + 1
    for start, stop in reversed(spans):
        if stop > end:
            continue  # one inside another: the next round's
        new = _as_lvalue(data[start:stop].decode())
        if new is None:
            return None
        data, end = data[:start] + new.encode() + data[stop:], start
    # (a register variable has no address, which the rewrite takes)
    return _REGISTER_WORD.sub("", data.decode()) if spans else None


def refusal(text: str) -> str | None:
    """Why this preprocessed C can only run on the ARM (None: it can run here)."""
    for start, end in _asm_statements(text := _PINNED.sub("", text)):
        first = re.search(r"\(\s*((?:\"(?:[^\"\\]|\\.)*\"\s*)*)", text[start:end])
        body = "".join(re.findall(r"\"((?:[^\"\\]|\\.)*)\"", first[1])) if first else "?"
        if body.replace("\\n", "").replace("\\t", "").strip(" ;"):
            return "it has assembly instructions in its C"
    return None
