"""pret and SAT-R style projects write an unmatched function as a wrapper around its C draft:

    NONMATCH("asm/non_matching/x.inc", void Foo(args)) { draft C } END_NONMATCH

The library's Python `csource` (the last release with a Python package, which the app still runs) saw no definition in
it: a submitted match was appended as a second one and never compiled (a GBA game with about 190 such functions).
Here `find` returns the whole wrapper, so `replace` puts plain C in its place, and `definition` reads the draft as
plain C. decomprepair's Rust `csource` does the same for the repairs that run there.

`definition` and `unwrap` keep every offset and line break (what goes is written as spaces), so whoever slices,
searches or numbers lines in what `find` returned can go on doing so."""

import re
from functools import lru_cache

# `SA2_LABEL(sub_8004E14)`: a symbol spelled through a macro that adds its game's prefix (`sa2__`) in other games
_LABEL = re.compile(r"\b([A-Za-z0-9]+)_LABEL\s*\(\s*(\w+)\s*\)")
_OPEN = re.compile(r"^[ \t]*NONMATCH\s*\(", re.M)
_END = re.compile(r"\bEND_NONMATCH\b")
_NEXT = re.compile(r"\bNONMATCH\s*\(")
_CONDITIONAL = re.compile(r"^[ \t]*#[ \t]*(if|ifdef|ifndef|elif|else|endif)\b.*$", re.M)


def spelled(text: str, name: str) -> str:
    """`text` with each `X_LABEL(y)` that means `name` written as `name`, padded to the same length."""
    if "_LABEL" not in text:
        return text

    def write(m: re.Match) -> str:
        if name in (m[2], f"{m[1].lower()}__{m[2]}") and len(name) <= len(m[0]):
            return name.ljust(len(m[0]))
        return m[0]

    return _LABEL.sub(write, text)


def _spaces(chars: list[str], start: int, end: int) -> None:
    for i in range(start, end):
        if chars[i] not in "\r\n":
            chars[i] = " "


def _groups(clean: str) -> list[list[re.Match]]:
    """The directives of each `#if ... #endif` of `clean` (comments and strings blanked)."""
    stack: list[list[re.Match]] = []
    out = []
    for m in _CONDITIONAL.finditer(clean):
        if m[1] in ("if", "ifdef", "ifndef"):
            stack.append([m])
        elif stack:
            stack[-1].append(m)
            if m[1] == "endif":
                out.append(stack.pop())
    return out


def _cut(clean: str, start: int, end: int) -> tuple[int, int, list[list[re.Match]], int]:
    """A wrapper from `start` to `end` with the conditionals it cuts through: (its bounds, those conditionals, how
    many of them stay open above it). They come from a header split between two branches (`#if X` / NONMATCH(...) /
    `#else` / plain header / `#endif`, or the other way round) and from an END_NONMATCH inside its own `#if`. The
    bounds take in directives and headers, never other code: where the `#if` above holds declarations too, it stays,
    and what replaces the wrapper closes it first."""
    if not _CONDITIONAL.search(clean, start, end):
        return start, end, [], 0
    groups, cut, held = _groups(clean), [], 0

    def code(a: int, b: int) -> bool:
        return bool(re.search(r"[;{}]", clean[a:b]))

    grew = True
    while grew:
        grew = False
        for group in groups:
            inside = [start <= d.start() < end for d in group]
            if group in cut or all(inside) or not any(inside):
                continue
            opens = group[0].start()
            high = max(end, clean.find("\n", group[-1].end()) + 1 or len(clean))
            if code(end, high):
                continue
            if opens < start and code(opens, start):
                held += 1
            else:
                start = min(start, opens)
            end, grew = high, True
            cut.append(group)
    return start, end, cut, held


@lru_cache(maxsize=8)
def wrappers(text: str) -> tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...], int], ...]:
    """Each NONMATCH wrapper of `text`: (start, end, where its declaration starts, where it ends, the ranges that are
    the wrapper's and not the function's, how many `#if`s above it what replaces it must close)."""
    if "END_NONMATCH" not in text:
        return ()
    from decomprepair import csource

    clean, code = csource._blank(text), csource._code_only(text)
    out = []
    for m in _OPEN.finditer(code):
        depth, i, comma, close = 0, m.end() - 1, -1, -1
        while i < len(code):
            c = code[i]
            depth += (c == "(") - (c == ")")
            if depth == 0:
                close = i
                break
            if depth == 1 and c == "," and comma < 0:
                comma = i
            i += 1
        if comma < 0 or close < 0:
            continue
        ending = _END.search(code, close)
        following = _NEXT.search(code, close)
        if ending is None or (following and following.start() < ending.start()):
            continue
        start, end = m.start(), ending.end()
        newline = text.find("\n", end)
        end = len(text) if newline < 0 else newline + 1
        keyword = start + len(m[0]) - len(m[0].lstrip())
        dropped = [(keyword, comma + 1), (close, close + 1), (ending.start(), ending.end())]
        start, end, cut, held = _cut(clean, start, end)
        for group in cut:
            # the wrapper's own branch of a split header stays; the directives and the other branches go
            for d in group:
                dropped.append((d.start(), d.end()))
            for opening, closing in zip(group, group[1:]):
                a, b = opening.end(), closing.start()
                if not a <= keyword < b and not re.search(r"[;{}]", clean[a:b]):
                    dropped.append((a, b))
        out.append((start, end, comma + 1, close, tuple(dropped), held))
    return tuple(out)


def unwrap(text: str) -> str:
    """`text` with its NONMATCH wrappers written as spaces, leaving plain definitions at the same offsets."""
    found = wrappers(text)
    if not found:
        return text
    chars = list(text)
    for *_, dropped, _held in found:
        for a, b in dropped:
            _spaces(chars, a, b)
    return "".join(chars)


def definition(text: str, span: tuple[int, int]) -> str:
    """The code at `span` (as `find` gave it) as plain C, the same length."""
    return unwrap(text)[span[0]:span[1]] if wrappers(text) else text[span[0]:span[1]]


def plain(text: str, span: tuple[int, int]) -> str:
    """The definition at `span` by itself: exactly the file's text, or for a wrapper its draft as plain C."""
    if not wrappers(text):
        return text[span[0]:span[1]]
    code = definition(text, span)
    if code == text[span[0]:span[1]]:
        return code
    return "\n".join(line.rstrip() for line in code.split("\n")).strip() + "\n"


def closing(text: str, span: tuple[int, int]) -> str:
    """What must be written before code that replaces `span`: an `#endif` for each `#if` the wrapper there leaves
    open above it."""
    return next(("#endif\n" * held for start, end, *_, held in wrappers(text) if (start, end) == tuple(span)), "")


def install(csource) -> None:
    """Teach the library's Python `csource` the wrapper and the label macro, for every caller of it."""
    if getattr(csource, "definition", None) is definition:
        return
    plain_find, plain_replace, plain_opens_body = csource.find, csource.replace, csource.opens_body

    def find(text: str, name: str) -> tuple[int, int] | None:
        """(start, end) of the definition of `name`, of its NONMATCH wrapper or of its asm stub; None when absent."""
        written = spelled(text, name)
        found = plain_find(written, name)
        if "END_NONMATCH" not in text:
            return found
        simple = name.split("::")[-1]
        code = csource._code_only(written)
        named = re.compile(rf"(?<![\w:~]){re.escape(simple)}\s*\(")
        for start, end, decl, close, *_ in wrappers(text):
            if named.search(code, decl, close):
                # a definition of its own before the wrapper wins, as between any two definitions; one inside it is
                # the wrapper's other header
                return found if found and found[1] <= start else (start, end)
        return found

    def get(text: str, name: str) -> str | None:
        span = find(text, name)
        return plain(text, span) if span else None

    def replace(text: str, name: str, code: str) -> str:
        """Put `code` in place of the function (its whole NONMATCH wrapper, or its stub); append it when absent."""
        if wrappers(code):
            code = plain(code, (0, len(code)))
        if span := find(text, name):
            code = closing(text, span) + code.lstrip("\n")
        return plain_replace(text, name, code)

    def opens_body(text: str, span: tuple[int, int], name: str) -> bool:
        return plain_opens_body(spelled(text, name), span, name)

    csource.find, csource.get, csource.replace, csource.opens_body = find, get, replace, opens_body
    csource.unwrap, csource.definition, csource.plain, csource.closing = unwrap, definition, plain, closing
