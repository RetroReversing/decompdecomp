"""Inline assembly in submitted C: finding it, and the few short statements a user may allow.

A match comes from C, so every submission with an `asm` in it is refused (compiler.check_source, forks: forkengine).
Some functions are C but for a few instructions no compiler prints: a sound library's fixed delay of nops between two
DMA writes, a register kept on the stack around one call, `mov r2, pc` before a jump into RAM. The user, and only the
user, may allow those for a function or a project (asm_allowance.py). This module is the check either way:

- `present`: whether C has inline assembly, however it is spelled (over a line splice, pasted from pieces, hidden
  between two stray quotes, or through a macro of the shared header);
- `amount`: how much a match has, which makes it an "Inline asm" function and not one matched in C (asm_type.py);
- `statements`: what each piece of it says, every macro expanded, to hold against a function's evidence;
- `check`: with the allowance, whether what it has is only short statements of plain instructions. Everything else
  stays refused: assembler directives (.incbin, .include, .byte, .word...), labels, whole assembly functions,
  statements outside a function, asm names of variables, naked functions, more than a few instructions.

Submitted C is untrusted (rooms, saved folders, other games), and an assembler reads files and writes any bytes it is
told to. So the text of a statement is matched against what an instruction looks like, never against a list of what is
bad alone, and anything this reader can't be sure how the compiler reads is refused.
"""

from __future__ import annotations

import re
import sys
from bisect import bisect_right
from functools import lru_cache

MAX_STATEMENT = 7   # instructions in one statement (a call into RAM that sets its own return address takes seven)
MAX_FUNCTION = 12   # and in everything submitted for one function, each use of a macro counted

_SPELLINGS = ("asm", "_asm", "__asm", "asm__", "__asm__")
_KEYWORD = re.compile(r"(?<![\w$])(?:__asm__|__asm|_asm|asm__|asm)(?![\w$])")
_COMMENT = r"//[^\n]*|/\*.*?\*/"
# Old GCCs take a string over several lines; newer ones and every compiler's skipped text (`#if 0`, `#error don't`)
# end it with the line. C is read both ways, so neither reading can hide what the other compiles.
# The third takes a quote left open to the end of its line, as compilers do in a `#define` or skipped text: read
# otherwise, `/*` after it opened a comment that hid the next lines.
_TOKENS = tuple(re.compile(_COMMENT + "|" + strings, re.S) for strings in (
    r'"(?:\\.|[^"\\])*"' + r"|'(?:\\.|[^'\\])*'", r'"(?:\\.|[^"\\\n])*"' + r"|'(?:\\.|[^'\\\n])*'",
    r'"(?:\\.|[^"\\\n])*"?' + r"|'(?:\\.|[^'\\\n])*'?"))
_TRIGRAPHS = {"??=": "#", "??/": "\\", "??<": "{", "??>": "}", "??(": "[", "??)": "]", "??'": "^", "??!": "|", "??-": "~"}
_DEFINE = re.compile(r"(?m)^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(\([^)\n]*\))?([^\n]*)")
_DIRECTIVE = re.compile(r"(?m)^[ \t]*#[^\n]*")
_WORD = re.compile(r"[A-Za-z_]\w*")
_STRING = re.compile(r'"((?:\\.|[^"\\\n])*)"')
_OPERAND_STRING = re.compile(r"[=+&%\w*,#!?$]*")

# One instruction: a mnemonic (`mov`, `b.n`, `add.`) and operands. No `.` starts anything, no `:` (a label), no `=`
# (a literal pool, an assembler variable), no quote and no backslash: what every directive and data line needs.
_INSTRUCTION = re.compile(r"([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9]+)*\.?)(?:[ \t]+([\w$%#,+\-()\[\]{}!^* \t]*))?")
# Directives some assemblers take without a dot (armasm, MASM, CodeWarrior), and `name directive value`
_DATA_WORDS = frozenset(("db dw dd dq dt df dc dcb dcw dcd dcq dcdu dcwu dcqu dcdo dci dcfs dcfd dcfsu dcfdu equ equs "
                         "macro endm proc endp segment ends req rn qn dn sn cp cn fn").split())
_DIRECTIVE_WORDS = _DATA_WORDS | frozenset((
    "align even org include incbin get getl section area text data bss rept irp irpc space string ascii asciz skip "
    "fill zero byte word hword half long quad octa opword emit _emit __emit __emit__ entry nofralloc fralloc frfree "
    "machine smclass extern extrn export import public global globl comm lcomm end pool ltorg inst nops assert "
    "db_repeat struct union title name code16 code32 arm thumb glabel endlabel dlabel jlabel alabel ehlabel nonmatching").split())
_NAKED = re.compile(r"\b(?:__attribute__|__attribute|__declspec)\s*\(\s*\(?(?:[^()]|\([^()]*\))*?"
                    r"\b(?:__)?(?:naked|section|alias)(?:__)?\b")


class AsmRefused(ValueError):
    """What inline assembly was refused for, as a sentence the agent can act on."""


class Allowance(int):
    """How many instructions of inline assembly a function's C may have, and (`check_statements`) which: called with
    `statements(source)`, it raises AsmRefused for one the function's evidence doesn't cover."""

    check_statements = None
    why = ""  # of none at all: what an agent reads instead of the general rule

    def __new__(cls, most: int, check_statements=None):
        self = super().__new__(cls, most)
        self.check_statements = check_statements
        return self


def limit(n_insns: int | None) -> int:
    """How many instructions of inline assembly an allowed function of this size may have: a few, and never more than
    half of it, so what is submitted is still a C function."""
    return min(MAX_FUNCTION, (n_insns or 0) // 2)


def _unsplice(text: str) -> str:
    return re.sub(r"\\\r?\n", "", text) if "\\" in text else text


# Newer GCCs also join a line whose backslash has spaces after it; older ones don't
_LOOSE_SPLICE = re.compile(r"\\[ \t]+\r?\n")
# `//*` to a C89 compiler without `//`: a division, then a comment that may end on the same line
_C89_COMMENT = re.compile(r'/\*.*?\*/|"(?:\\.|[^"\\\n])*"', re.S)


def _blank(text: str, token, *, strings: bool = True) -> str:
    """`text` with its comments (and strings) as spaces, every other character where it was."""
    return token.sub(lambda m: m[0] if not strings and m[0][0] in "\"'" else " " * len(m[0]), text).replace(
        "%:%:", "##  ").replace("%:", "# ")


def readings(source: str):
    """The ways a compiler may read `source`, its comments blanked and its strings kept (source_rules)."""
    for text in _variants(source):
        for token in (*_TOKENS, _C89_COMMENT) if "//*" in text else _TOKENS:
            yield _blank(text, token, strings=False)


def _variants(source: str):
    """`source` as compilers join its lines and read its trigraphs."""
    texts = [source]
    if "??" in source:
        texts.append(re.sub(r"\?\?[=/<>()'!-]", lambda m: _TRIGRAPHS[m[0]], source))
    texts += [_LOOSE_SPLICE.sub("", text) for text in texts if _LOOSE_SPLICE.search(text)]
    yield from map(_unsplice, texts)


def blanked(source: str):
    """The ways a compiler may read `source`, comments and strings blanked."""
    for text in _variants(source):
        for token in _TOKENS:
            yield _blank(text, token)


def _macros(mask: str) -> dict[str, list[tuple[int, int]]]:
    """{macro: where each of its bodies is} of blanked C."""
    found: dict[str, list[tuple[int, int]]] = {}
    for m in _DEFINE.finditer(mask):
        found.setdefault(m[1], []).append(m.span(3))
    return found


def _closing(mask: str, at: int, close: str) -> int:
    """Where the bracket opened at `at` closes, or -1."""
    opening, depth = mask[at], 0
    for i in range(at, len(mask)):
        if mask[i] == opening:
            depth += 1
        elif mask[i] == close:
            depth -= 1
            if not depth:
                return i
    return -1


def _spelled(pieces: set[str]) -> bool:
    """Whether joining two or more of `pieces` can spell an asm keyword."""
    for word in _SPELLINGS:
        reach = {0: 0}
        for at in range(len(word)):
            if at in reach:
                for piece in pieces:
                    if word.startswith(piece, at):
                        end = at + len(piece)
                        reach[end] = max(reach.get(end, 0), reach[at] + 1)
        if reach.get(len(word), 0) > 1:
            return True
    return False


def _pasted(mask: str, header: "Header") -> bool:
    """Whether a `##` could put an asm keyword together: from what the pasting macros say and are given."""
    if "##" not in mask and not header.pasting:
        return False
    bodies = {name: [mask[a:b] for a, b in spans] for name, spans in _macros(mask).items()}
    pasting = {name for name, texts in bodies.items() if any("##" in t for t in texts)} | header.pasting
    grown = True
    while grown:
        more = {n for n, texts in bodies.items() if n not in pasting
                and any(w in pasting for t in texts for w in _WORD.findall(t))}
        grown = bool(more)
        pasting |= more
    pieces: set[str] = set()
    for m in _WORD.finditer(mask):
        if m[0] not in pasting:
            continue
        opening = re.compile(r"\s*\(").match(mask, m.end())
        if opening:
            end = _closing(mask, opening.end() - 1, ")")
            pieces.update(_WORD.findall(mask[opening.end():end if end >= 0 else len(mask)]))
        for text in bodies.get(m[0], ()):
            pieces.update(re.findall(r"\w+", text))
    todo = list(pieces)
    while todo:  # an argument that is itself a macro is expanded before an outer macro pastes it
        for text in bodies.get(todo.pop(), ()):
            fresh = set(re.findall(r"\w+", text)) - pieces
            pieces |= fresh
            todo += fresh
    return _spelled({p for p in pieces if any(p in word for word in _SPELLINGS)})


class Header:
    """What of a shared header matters here: the names in it that bring assembly to C that uses them."""

    def __init__(self, text: str):
        self.names: dict[str, int] = {}   # {macro or inline function: its instructions}
        self.lines: dict[str, list[tuple[str, ...]]] = {}  # {macro or inline function: its statements}
        self.macros: frozenset[str] = frozenset()  # those of them that are macros
        self.bad: dict[str, str] = {}     # {macro or function: why its assembly is never allowed}
        self.problem: str | None = None   # assembly of the header itself, compiled with every function
        self.pasting: set[str] = set()
        if "asm" not in text and "##" not in text and "%:%:" not in text:
            return
        mask = _blank(_unsplice(text), _TOKENS[1])
        self.pasting = {name for name, spans in _macros(mask).items() if any("##" in mask[a:b] for a, b in spans)}
        if not _KEYWORD.search(mask):
            return
        unit = _Unit(text, Header(""), of_header=True)
        self.names, self.bad, self.problem = unit.weights(), unit.bad, unit.outside
        self.lines = {name: unit.lines(name) for name in self.names}
        self.macros = frozenset(unit.macros) & (self.names.keys() | self.bad.keys())


@lru_cache(maxsize=16)
def _header(text: str) -> Header:
    return Header(text)


def header(context: "str | Header") -> Header:
    """What a function's shared header brings: from its text, or already read (a project's own files: `merged`)."""
    return context if isinstance(context, Header) else _header(context)


def merged(texts, *, macros_only: bool = False, beside: "tuple[Header, ...]" = ()) -> Header:
    """One Header of a project's many header files: which names bring assembly to C that uses them. What such a file
    has outside macros and functions (asm names of variables) isn't the submitter's, so it is no problem here.
    `macros_only`: of a source file, whose functions are code of their own. `beside`: headers already read."""
    out = Header("")
    for one in (*beside, *map(Header, texts)):
        for name, count in one.names.items():
            if not macros_only or name in one.macros:
                out.names[name] = max(count, out.names.get(name, 0))
                out.lines.setdefault(name, one.lines.get(name, []))
        out.bad.update((n, why) for n, why in one.bad.items() if not macros_only or n in one.macros)
        out.macros |= one.macros
    return out


class _Unit:
    """One text of C taken apart: its macros and functions, and the assembly in each."""

    def __init__(self, source: str, shared: Header, context: "str | Header" = "", *, of_header: bool = False):
        self.shared, self.shared_text, self.of_header = shared, context, of_header
        text = _unsplice(source)
        self.code = _blank(text, _TOKENS[1], strings=False)
        self.mask = _blank(text, _TOKENS[1])
        self.bad: dict[str, str] = {}
        self.outside: str | None = None
        self.statements: list[tuple[int, int]] = []
        self.macros = _macros(self.mask)
        self.spans: dict[str, list[tuple[int, int]]] = {n: list(s) for n, s in self.macros.items()}
        self.counts: dict[tuple[int, int], int] = {}
        self.said: dict[tuple[int, int], list[tuple[int, tuple[str, ...]]]] = {}  # {body: [(where, its instructions)]}
        # the code itself: directives blanked, so what a macro says is only read as the macro's
        self.plain = _DIRECTIVE.sub(lambda m: " " * len(m[0]), self.mask)
        self.functions: list[tuple[str | None, tuple[int, int]]] = []
        self._find_functions()
        self._read()

    def _find_functions(self) -> None:
        depth, chunk, start = 0, 0, 0
        for m in re.finditer(r"[{};]", self.plain):
            if m[0] == "{":
                if not depth:
                    start = m.end()
                depth += 1
            elif m[0] == "}":
                depth = max(0, depth - 1)
                if not depth:
                    said = re.search(r"([A-Za-z_]\w*)\s*\(", self.plain[chunk:start - 1])
                    name = said[1] if said else None
                    self.functions.append((name, (start, m.start())))
                    if name:
                        self.spans.setdefault(name, []).append((start, m.start()))
                    chunk = m.end()
            elif not depth:
                chunk = m.end()

    def _read(self) -> None:
        bodies = sorted((*(s for spans in self.macros.values() for s in spans), *(s for _, s in self.functions)))
        starts = [a for a, _ in bodies]
        owner = {s: name for name, spans in self.spans.items() for s in spans}
        macro_spans = {s for spans in self.macros.values() for s in spans}
        for m in _KEYWORD.finditer(self.mask):
            at = bisect_right(starts, m.start()) - 1
            span = bodies[at] if at >= 0 and m.start() < bodies[at][1] else None
            if span is None:
                if self.of_header and self._linker_name(m.end()):
                    continue  # `extern int f(void) __asm__("g");`, as system headers have: a name, no code
                self.outside = self.outside or ("inline assembly goes inside the function, as a statement of its own, "
                                                "not outside it")
                continue
            try:
                end, text = self._statement(m, span, span in macro_spans)
                count = instructions(text)
            except AsmRefused as error:
                name = owner.get(span)
                if name is None or not self.of_header:
                    self.outside = self.outside or str(error)
                if name is not None:
                    self.bad.setdefault(name, str(error))
                continue
            self.statements.append((m.start(), end))
            self.counts[span] = self.counts.get(span, 0) + count
            self.said.setdefault(span, []).append((m.start(), split(text)))
        if not self.of_header:
            named = {n for n, spans in self.macros.items() if any(s in self.counts for s in spans)} | self.shared.macros
            named |= self._carriers(named)
            for m in _WORD.finditer(self.plain) if named else ():
                if m[0] not in named:
                    continue
                at = bisect_right(starts, m.start()) - 1
                if at < 0 or m.start() >= bodies[at][1]:
                    self.outside = self.outside or f"{m[0]} has inline assembly: use it inside the function, as a statement"
                else:
                    try:
                        self._stands_alone(m.start(), bodies[at], False, m[0])
                    except AsmRefused as error:
                        self.outside = self.outside or str(error)

    def _carriers(self, named: set[str]) -> set[str]:
        """The macros that use one of `named`, and those that use them."""
        found: set[str] = set()
        while more := {n for n, spans in self.macros.items() if n not in named | found
                       and any(w in named or w in found for a, b in spans for w in _WORD.findall(self.mask[a:b]))}:
            found |= more
        return found

    def _linker_name(self, at: int) -> bool:
        return re.compile(r'\s*\(\s*(?:"[\w.$]*"\s*)+\)').match(self.code, at) is not None

    def _stands_alone(self, at: int, span: tuple[int, int], macro: bool, what: str = "inline assembly") -> None:
        """Refuse what isn't a statement: the asm name of a variable or function (`int x asm("r4")`), an argument."""
        text = self.mask if macro else self.plain
        before = text[span[0]:at]
        if before.count("(") != before.count(")"):
            raise AsmRefused(f"{what} is a statement of its own, not part of an expression or a macro's argument")
        said = before.rstrip()
        if said and said[-1] not in ";{}:" and not re.search(r"\b(?:do|else)$", said):
            raise AsmRefused(f"{what} is a statement of its own: put it after a `;` or a brace (asm names and "
                             "register bindings of variables are not allowed)")

    def _statement(self, m, span: tuple[int, int], macro: bool) -> tuple[int, str]:
        """(where the statement at `m` ends, what it says), or AsmRefused."""
        self._stands_alone(m.start(), span, macro)
        at = re.compile(r"(?:\s*\b(?:__volatile__|__volatile|volatile)\b)?\s*").match(self.mask, m.end()).end()
        opening = self.mask[at:at + 1]
        if opening == "{":
            end = _closing(self.mask, at, "}")
            if end < 0 or end > span[1]:
                raise AsmRefused("inline assembly: unbalanced braces")
            body = self.code[at + 1:end]
            known = self.macros.keys() | _names(self.shared_text)
            if word := next((w for w in _WORD.findall(body) if w in known), None):
                raise AsmRefused(f"inline assembly: `{word}` is a macro; write the instructions out")
            return end + 1, body
        if opening != "(":
            raise AsmRefused('inline assembly is only allowed as a short statement, asm("instruction\\n\\tinstruction"); '
                             "not as a whole function")
        end = _closing(self.mask, at, ")")
        if end < 0 or end > span[1]:
            raise AsmRefused("inline assembly: unbalanced parentheses")
        after = self.mask[end + 1:span[1]].lstrip()
        if after[:1] not in ("", ";"):
            raise AsmRefused("inline assembly is a statement of its own: end it with `;`")
        here, template = at + 1, ""
        while piece := re.compile(r'\s*"((?:\\.|[^"\\\n])*)"').match(self.code, here):
            template += piece[1]
            here = piece.end()
        rest = self.mask[here:end]
        if rest.strip() and rest.lstrip()[0] != ":":
            raise AsmRefused("inline assembly: write the instructions as string literals, with no macro among them")
        if re.search(r"[{};]", rest) or _KEYWORD.search(rest):
            raise AsmRefused("inline assembly: its operands are plain expressions")
        for text in _STRING.findall(self.code[here:end]):
            if not _OPERAND_STRING.fullmatch(text):
                raise AsmRefused(f'inline assembly: "{text}" is not a constraint or a register')
        if bad := re.search(r"\\[^nt]", template):
            raise AsmRefused(f"inline assembly: only \\n and \\t may be escaped in it, not {bad[0]}")
        return end + 1, template.replace("\\n", "\n").replace("\\t", "\t")

    def weights(self) -> dict[str, int]:
        """{macro or function: the instructions of assembly one use of it brings}; those with none left out."""
        out: dict[str, int] = dict(self.shared.names)
        spans, on_way = self.spans, set()

        def weigh(name: str) -> int:
            if name in out:
                return out[name]
            if name not in spans or name in on_way:
                return 0
            on_way.add(name)
            total = max(self._total(span, weigh) for span in spans[name])
            on_way.discard(name)
            out[name] = total
            return total
        for name in list(spans):
            weigh(name)
        self._weigh = weigh
        return {n: c for n, c in out.items() if c}

    def lines(self, name: str) -> list[tuple[str, ...]]:
        """The statements one use of the macro or function `name` brings."""
        return [line for span in self.spans.get(name, ()) for line in self.expand(span, {name})]

    def expand(self, span, on_way=frozenset()) -> list[tuple[str, ...]]:
        """The statements of the body at `span`, in order, those of the macros it uses with them. A function of the
        submitted C itself is not expanded: its own statements are counted where it is written."""
        found = [(at, [said]) for at, said in self.said.get(span, ())]
        for m in _WORD.finditer(self.mask, *span):
            name = m[0]
            if name in self.macros and name not in on_way:
                for body in self.macros[name]:
                    found.append((m.start(), self.expand(body, {*on_way, name})))
            elif name not in self.spans and name in self.shared.lines:
                found.append((m.start(), self.shared.lines[name]))
        return [said for _, group in sorted(found, key=lambda f: f[0]) for said in group]

    def _total(self, span, weigh) -> int:
        return self.counts.get(span, 0) + sum(weigh(w) for w in _WORD.findall(self.mask[span[0]:span[1]])
                                              if w in self.spans or w in self.shared.names)


def _names(text: "str | Header") -> frozenset[str]:
    return text.macros if isinstance(text, Header) else _defined(text)


@lru_cache(maxsize=4)
def _defined(text: str) -> frozenset[str]:
    return frozenset(m[1] for m in _DEFINE.finditer(_blank(_unsplice(text), _TOKENS[1]))) if text else frozenset()


def split(text: str) -> tuple[str, ...]:
    """A statement's instructions, one each."""
    return tuple(line for part in re.split(r"[\n;]", text) if (line := part.strip()))


def instructions(text: str) -> int:
    """How many instructions `text` has (one a line, or parted by `;`); AsmRefused for anything else in it."""
    count = 0
    for line in re.split(r"[\n;]", text):
        line = line.strip()
        if not line:
            continue
        m = _INSTRUCTION.fullmatch(line)
        words = [w.lower() for w in re.findall(r"[A-Za-z_]\w*", line)[:2]]
        if m is None or m[1].lower().rstrip(".") in _DIRECTIVE_WORDS or m[1].split(".")[0].lower() in _DATA_WORDS \
                or (len(words) > 1 and words[1] in _DATA_WORDS):
            raise AsmRefused(f"inline assembly may only have instructions, not `{line[:60]}` (no directives, data, "
                             "labels or literal pools)")
        count += 1
    if count > MAX_STATEMENT:
        raise AsmRefused(f"inline assembly: {count} instructions in one statement, at most {MAX_STATEMENT}: "
                         "write the rest in C")
    return max(1, count)  # (an empty statement still steers the compiler: it counts, so the match is marked)


def present(source: str, context: "str | Header" = "") -> bool:
    """Whether `source` has inline assembly, its own or through a macro or inline function of the header `context`."""
    shared = header(context)
    if shared.problem:
        return True
    brought = bool(shared.names or shared.bad or shared.pasting)
    if not brought and not any(mark in source for mark in ("asm", "\\", "##", "%:%:", "??")):
        return False
    if "//*" in source and re.search(_KEYWORD.pattern + r"[^;\n]*[({]", _blank(_unsplice(source), _C89_COMMENT)):
        return True
    masks = list(blanked(source))
    return any(_KEYWORD.search(mask) or _pasted(mask, shared) for mask in masks) or brought and any(
        w in shared.names or w in shared.bad for mask in masks for w in _WORD.findall(mask))


def check(source: str, allowed: int, context: "str | Header" = "") -> tuple[int, str]:
    """(instructions of inline assembly, `source` without the statements) when all of it may stay, else AsmRefused.
    `allowed`: the most instructions this function may have (`limit`), or an Allowance, which also says which."""
    shared = header(context)
    if shared.problem:
        raise AsmRefused("the shared header has assembly outside any macro or function: " + shared.problem)
    text = _unsplice(source)
    masks = [_blank(text, token) for token in _TOKENS]
    if "??" in source or "//*" in source or _LOOSE_SPLICE.search(source) or masks[0] != masks[1]:
        raise AsmRefused("inline assembly is allowed here, but not beside trigraphs, `//*` or a quote left open")
    if _pasted(masks[1], shared):
        raise AsmRefused("inline assembly is written out, never pasted together with ##")
    if _NAKED.search(masks[1]):
        raise AsmRefused("section, alias and naked attributes are not allowed")
    if any(masks[1].count("{", a, b) != masks[1].count("}", a, b) for spans in _macros(masks[1]).values()
           for a, b in spans):
        raise AsmRefused("inline assembly is allowed here, but not beside a macro with an unbalanced brace")
    unit = _Unit(source, shared, context)
    if unit.outside:
        raise AsmRefused(unit.outside)
    used = set(_WORD.findall(unit.mask))
    if name := next((n for n in shared.bad if n in used), None):
        raise AsmRefused(f"the header's {name}: {shared.bad[name]}")
    try:
        unit.weights()
        total = sum(unit._total(span, unit._weigh) for _, span in unit.functions)
    except RecursionError:
        raise AsmRefused("inline assembly: its macros are nested too deeply") from None
    if any(name is None and unit._total(span, unit._weigh) for name, span in unit.functions):
        raise AsmRefused("inline assembly: write the function that has it as a plain `type name(arguments) { ... }`")
    if total > allowed:
        raise AsmRefused(f"{total} instructions of inline assembly, at most {allowed} in this function: "
                         "write the rest in C")
    if (covered := getattr(allowed, "check_statements", None)) is not None:
        covered([said for _, span in unit.functions for said in unit.expand(span)])
    out = list(text)
    for a, b in unit.statements:
        out[a:b] = " " * (b - a)
    return total, "".join(out)


def amount(source: str | None, context: "str | Header" = "") -> int:
    """How many instructions of inline assembly a match's C has (0: it is C alone). What a compile would refuse is
    still there, so it counts: this says what a source is, not whether it may be."""
    if not source:
        return 0
    shared = header(context)
    if shared.problem:  # the header's own, in every function's object: not this function's doing
        shared = _without_problem(shared)
    if not present(source, shared):
        return 0
    try:
        return max(1, check(source, sys.maxsize, shared)[0])
    except AsmRefused:
        return 1


def _without_problem(shared: Header) -> Header:
    out = Header("")
    out.__dict__.update(shared.__dict__, problem=None)
    return out


def statements(source: str, context: "str | Header" = "") -> list[tuple[str, ...]]:
    """The statements of inline assembly in C that `check` accepts, macros expanded, each as its instructions."""
    out: list[tuple[str, ...]] = []
    check(source, Allowance(sys.maxsize, out.extend), context)
    return out


def brings_more(before: str, after: str) -> bool:
    """Whether a change of the shared header adds inline assembly to what it had."""
    if not present(after):
        return False
    old, new = header(before), header(after)
    return not present(before) or {*new.names.items(), *new.bad} != {*old.names.items(), *old.bad} or \
        new.problem != old.problem
