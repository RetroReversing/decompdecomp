"""A C draft made buildable by IDO's C++ front end (ido-7.1-ncc, ido-5.3-ncc).

A game written in C++ has drafts that m2c writes as C, and a C++ compiler refuses them for reasons that change no
instruction: `NULL` is `((void *)0)` in the project's header, which no pointer accepts in C++; a prototype or the
function itself gets C++ linkage and doesn't link; `f();` means no parameters; and C's implicit `void *`, integer and
pointer conversions are errors (`setSubSlotState(M2C_FIELD(a, s32 *, 0x14) + 0x78, 6U);`). Without these fixes the
profile looks hopeless ("no score") and no search can start from it. The first three are read off the text; the casts
come from the compiler's own errors, one call of the judge a round.
"""
from __future__ import annotations

import re

ROUNDS = 4
_SKIP = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*[\s\S]*?\*/|//[^\n]*'
_NULL = re.compile(rf'({_SKIP})|\bNULL\b')
_ALREADY_CPP = re.compile(r'\bextern\s*"C"|::|\bclass\b|\btemplate\b|\bnamespace\b|\boperator\b|\bvirtual\b')
# a top-level prototype or definition (`type name(` at the start of a line, then `);` or `) {`)
_TOP = re.compile(r'^(?P<type>(?!(?:extern|static|inline|typedef|return|struct[ \t]*\{|union|enum|if|else|for|while|switch)\b)'
                  r'[A-Za-z_][\w \t]*?[ \t*]+)(?P<name>[A-Za-z_]\w*)[ \t]*\((?P<args>[^;{}]*?)\)(?P<end>\s*[;{])', re.M)
_EXTERN = re.compile(r'^extern[ \t]+(?=(?!"C")[A-Za-z_][\w \t]*?[ \t*]+[A-Za-z_]\w*[ \t]*\()', re.M)
# a record type defined inside a cast, `((struct { f32 f; } *)p)->f`, which repair families write and C++ refuses
_CAST_RECORD = re.compile(r'\(struct\s*\{(?P<body>[^{}]*)\}\s*(?P<stars>\*+)\)')
_ERROR = re.compile(r'^"func\.cpp", line (?P<line>\d+): error(?:\(\d+\))?: (?P<message>[^\n]*(?:\n {10}[^\n]*)*)\n'
                    r'(?P<shown> {6}[^\n]*)\n(?P<caret> *\^)', re.M)
_TARGET = re.compile(r'(?:incompatible with parameter of type|cannot be assigned to an entity of type|'
                     r'cannot be used to initialize an entity of type) "(?P<to>[^"]+)"')
_FROM = re.compile(r'(?:argument|value) of type "(?P<of>[^"]+)"')

# (the casts a compile found, so a later step given the same text builds the text that compiles)
_RESOLVED: dict[tuple[str, str], str] = {}
_REMEMBERED = 512


def applies(toolchain: str) -> bool:
    return toolchain.startswith('ido') and toolchain.endswith('-ncc')


def adapted(toolchain: str, source: str) -> str:
    """`source` as the C++ front end can read it, as far as the text alone says; unchanged for any other compiler."""
    if not applies(toolchain):
        return source
    if known := _RESOLVED.get((toolchain, source)):
        return known
    out = _records_named(_NULL.sub(lambda m: m[1] or '0', source))
    if _ALREADY_CPP.search(out):
        return out
    out = _EXTERN.sub('', out)

    def linkage(m):
        args = '...' if not m['args'].strip() and m['end'].strip() == ';' else m['args']
        return f'extern "C" {m["type"]}{m["name"]}({args}){m["end"]}'

    return _TOP.sub(linkage, out)


def _records_named(source: str) -> str:
    """Records defined inside casts given names at the top of the file: C++ allows no type definition in a cast."""
    bodies = list(dict.fromkeys(m['body'] for m in _CAST_RECORD.finditer(source)))
    if not bodies:
        return source
    out = _CAST_RECORD.sub(lambda m: f'(CppRecord{bodies.index(m["body"])} {m["stars"]})', source)
    return ''.join(f'typedef struct {{{body}}} CppRecord{i};\n' for i, body in enumerate(bodies)) + out


def _end_of_expression(text: str, start: int) -> int:
    """Where the expression starting at `start` ends: the first `,`, `;`, `)` or `]` outside its own brackets."""
    depth, i = 0, start
    token = re.compile(_SKIP + r'|.', re.S)
    while i < len(text):
        piece = token.match(text, i)
        ch = piece[0]
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            if not depth:
                return i
            depth -= 1
        elif ch in ',;' and not depth:
            return i
        i = piece.end()
    return i


def casts(source: str, log: str) -> str:
    """`source` with the casts the C++ front end's errors in `log` ask for, or `source` itself when there are none to add.
    Only conversions C makes by itself: one side a pointer."""
    lines = source.split('\n')
    starts, at = [], 0
    for line in lines:
        starts.append(at)
        at += len(line) + 1
    spots = {}
    for error in _ERROR.finditer(log):
        message = ' '.join(error['message'].split())
        to, of = _TARGET.search(message), _FROM.search(message)
        number = int(error['line']) - 1
        if not to or not of or '<' in to['to'] or not 0 <= number < len(lines):
            continue
        if '*' not in to['to'] and '*' not in of['of']:
            continue
        shown = error['shown']
        offset = len(error['caret']) - 1 - (len(shown) - len(shown.lstrip()))
        line = lines[number]
        column = len(line) - len(line.lstrip()) + offset
        if offset < 0 or column >= len(line) or not line.lstrip().startswith(shown.strip()[:offset + 1]):
            continue
        if line[column] == '=' and not line.startswith('==', column):  # (an assignment's error points at the `=`)
            column = len(line) - len(line[column + 1:].lstrip())
        spots[starts[number] + column] = to['to']
    out = source
    for start in sorted(spots, reverse=True):
        end = _end_of_expression(out, start)
        if end > start:
            out = f'{out[:start]}({spots[start]}) ({out[start:end].rstrip()}){out[end:]}'
    return out


def remember(toolchain: str, source: str, resolved: str) -> None:
    if len(_RESOLVED) >= _REMEMBERED:
        _RESOLVED.clear()
    _RESOLVED[(toolchain, source)] = resolved


def judge(net, proj, fn, toolchain: str, flags, source: str):
    """`net._judge_with`, casting what the C++ front end refuses and compiling again, a few rounds. Returns
    (exact, diff or None, log, the source that was judged last)."""
    text = source
    exact, diff, log = net._judge_with(proj, fn, toolchain, flags, text)
    for _ in range(ROUNDS):
        if diff is not None or not applies(toolchain):
            break
        cast = casts(text, log or '')
        if cast == text:
            break
        text = cast
        exact, diff, log = net._judge_with(proj, fn, toolchain, flags, text)
    if text != source and diff is not None:
        remember(toolchain, source, text)
    return exact, diff, log, text


def as_built(net, proj, fn, toolchain: str, flags, source: str):
    """(exact, diff, the text) of a C source that IDO's C++ front end refused, written as it can read it; None when the
    compiler is another, there is nothing to rewrite, or that text doesn't build either. For the callers that judge a
    text as it was given (an agent's compiler trial, the skill's judge): the C of a function saved under a C profile got
    no score there for its `void f();` prototypes, and the closest profile looked like the worst."""
    from . import ido_compat
    if not applies(toolchain):
        return None
    text = ido_compat.adapted(toolchain, source)
    exact, diff, _, built = judge(net, proj, fn, toolchain, flags, text)
    return (exact, diff, built) if diff is not None and built != source else None


REWRITTEN = ('As written this C doesn\'t compile as C++. Judged with C linkage, `f()` prototypes as `f(...)` and the casts C '
             'makes by itself written out')
