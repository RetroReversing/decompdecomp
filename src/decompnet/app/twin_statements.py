"""Statements a look-alike's C lacks or has differently, written from the target's own instructions (app/twin_adapt.py).

twin_evidence changes tokens: a number, a name, a member's place. What is left of a near twin is often a statement: another
sum stored, a call with other arguments, a guard around a call, a value returned, a parameter more. The target's expressions
(arch/mips_flow.py) are written in the look-alike's own words: its parameters by their place, its locals by the call or line
that sets them, its pointers by the accesses both make, and members by the look-alike's structs (a member the struct lacks is
added where it has only filler). Each writer proposes; the judge decides.
"""
from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict

from ..arch import mips_values
from ..arch.mips_flow import FLOATS, negated
from ..arch.mips_values import _signed
from ..forks import csource
from . import lookalike_profiles as literal_text
from . import regional_adapt
from .twin_evidence import _arguments, _text, replace

TYPES = {(1, True): 'signed char', (1, False): 'unsigned char', (2, True): 'short', (2, False): 'unsigned short',
         (4, True): 'int', (4, False): 'unsigned int', (8, True): 'double'}
SWAPPED = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '==': '==', '!=': '!='}
MOVES = 40     # places a store or local is moved to in a round
LIMIT = 48       # sources one round proposes
NAME = r'[A-Za-z_]\w*'


class Unwritten(Exception):
    """An expression with a value the look-alike's C has no words for."""


def one_name_each(source):
    """The C with `f32 a, b;` in a struct as two members: the readers of its layout take one name a declaration."""
    def split(m):
        body = re.sub(rf'(?m)^([ \t]*|.*;[ \t]*)((?:struct\s+)?{NAME}(?:\s+{NAME})?)\s+({NAME}(?:\s*\[[^\]]*\])*(?:\s*,\s*{NAME}(?:\s*\[[^\]]*\])*)+)\s*;',
                      lambda d: d[1] + ' '.join(f'{d[2]} {name.strip()};' for name in d[3].split(',')), m[3])
        return m[0][:m.start(3) - m.start()] + body + m[0][m.end(3) - m.start():]
    for _ in range(4):
        source, before = regional_adapt.STRUCT.sub(split, source), source
        if source == before:
            break
    return source


def signature(source, function):
    """(start of the definition, its return type, [(name, type)] of its parameters, their span), or None."""
    span = csource.find(source, function)
    if not span:
        return None
    code = regional_adapt._code_only(source)
    m = re.search(rf'\b{re.escape(function)}\s*\(', code[span[0]:span[1]])
    if not m:
        return None
    opening = span[0] + m.end() - 1
    spans = _arguments(code, opening)
    if spans is None:
        return None
    named = []
    for lo, hi in spans:
        text = code[lo:hi].strip()
        if text in ('void', ''):
            continue
        name = re.search(rf'\(\s*\*\s*({NAME})\s*\)|({NAME})\s*(?:\[[^\]]*\]\s*)*$', text)
        if not name:
            return None
        named.append((name[1] or name[2], text[:name.start()].strip() + ('*' if name[1] or '[' in text else '')))
    close = spans[-1][1] if spans else code.index(')', opening)
    return span[0], code[span[0]:span[0] + m.start()].strip(), named, (opening + 1, close)


def places(named):
    """{the entry value of mips_flow: parameter name}, as o32 passes them: the first floats in $f12 and $f14, the rest by word."""
    out, word, floats = {}, 0, True
    for k, (name, kind) in enumerate(named):
        real = re.search(r'\b(f32|float|f64|double)$', kind)
        wide = real and real[1] in ('f64', 'double')
        if wide:
            word += word & 1
        if real and floats and k < 2:
            out['fparam', 12 + 2 * k] = name
        else:
            out['param', word] = name
        floats = floats and bool(real)
        word += 2 if wide else 1
    return out


def shape(value):
    """An expression without its names: what it reads becomes only its kind."""
    if not isinstance(value, tuple) or not value:
        return value
    if value[0] in ('phi', 'def', 'call'):
        return 'value'
    if value[0] in ('param', 'fparam', 'frame', 'address', 'high'):
        return value[0]
    if value[0] == 'load':
        return 'load', value[1]
    return tuple(shape(v) for v in value)


def inside(value, wanted):
    """The parts of `value` whose shape is `wanted`."""
    if not isinstance(value, tuple) or value[0] not in ('op', 'cast'):
        return []
    return [found for part in value[2:] if isinstance(part, tuple) for found in ([part] if shape(part) == wanted else inside(part, wanted))]


def same(one, other):
    """Whether two tests are one, or one and its opposite, whichever side each operand is on."""
    both = {shape(one), shape(negated(one))}
    both |= {(s[0], SWAPPED[s[1]], s[3], s[2]) for s in both if s[0] == 'op' and s[1] in SWAPPED}
    return shape(other) in both


def likely(word):
    """Whether a branch's delay slot runs only when it is taken (`bnel`, `bgezl`, `bc1tl`)."""
    return word >> 26 in (20, 21, 22, 23) or word >> 26 == 1 and word >> 16 & 2 or word >> 26 == 17 and word >> 21 & 31 == 8 and word >> 17 & 1


def _parts(value):
    """Every expression in an expression, itself too."""
    if isinstance(value, tuple) and value:
        if isinstance(value[0], str):
            yield value
        for part in value[1:]:
            yield from _parts(part)


def _outside(text):
    """An expression with what its brackets hold left out."""
    while (shorter := re.sub(r'\([^()]*\)|\[[^][]*\]', ' x ', text)) != text:
        text = shorter
    return text


def partly(text, value):
    """Whether `value`, of the last instruction a line `x = text;` came from, is only what the line reads: its sum can be made in
    the next line's delay slot, and counts as that line's."""
    return value[0] == 'load' and bool(re.search(r'[\w)\]]\s*[-+/%|^]\s*[\w(*]', _outside(text)))


def outline(value):
    """An expression with its numbers and parameters, but no word on which merge, call or stack slot is in it."""
    if not isinstance(value, tuple) or not value:
        return value
    return value[0] if value[0] in ('phi', 'def', 'call', 'frame') else tuple(outline(v) for v in value)


def alike_ends(value, other):
    """Whether two values are made the same way by the same number, where numbers end them (`i + 1` is not `p + 4`)."""
    ends = [v[-1] for v in (value, other) if v[0] in ('op', 'load')]
    return value[0] == other[0] and (value[0] != 'op' or value[1] == other[1]) and (
        len(ends) != 2 or not any(isinstance(e, int) or isinstance(e, tuple) and e[0] == 'int' for e in ends) or ends[0] == ends[1])


def kind(value):
    """An expression's shape with any number for each number."""
    if not isinstance(value, tuple) or not value:
        return value
    return 'number' if value[0] in ('int', 'float') else shape(value) if value[0] not in ('op', 'cast') else tuple(kind(v) for v in value)


def alike(body, theirs):
    """The pairs but those whose two instructions compute different things (`p + 0x18` beside `n - 5`): their numbers aren't one number changed."""
    ours = body.flow.defined
    return {i: j for i, j in body.pairs.items() if i not in ours or j not in theirs.defined or kind(ours[i][1]) == kind(theirs.defined[j][1])}


def realigned(body, theirs):
    """The pairs, with the stores through one pointer lined up by what they store and by how far their members moved. A
    constructor clears twenty members: by instruction kind any `sw $zero` is any other, and one member fewer pairs all after it
    with their neighbours. `theirs`: the target's Flow."""
    ours = body.flow
    bases = defaultdict(Counter)
    for i, j in body.pairs.items():
        a, b = ours.stores.get(i) or ours.loads.get(i), theirs.stores.get(j) or theirs.loads.get(j)
        if a and b and a[1][0] not in ('frame', 'address') and b[1][0] not in ('frame', 'address'):
            bases[a[1]][b[1]] += 1
    pairs, back = dict(body.pairs), {j: i for i, j in body.pairs.items()}
    for base, counts in bases.items():
        there = counts.most_common(1)[0][0]
        mine = [(i, s) for i, s in sorted(ours.stores.items()) if s[1] == base]
        other = [(j, s) for j, s in sorted(theirs.stores.items()) if s[1] == there]
        if not 4 <= len(mine) <= 60 or not 4 <= len(other) <= 60:
            continue
        for i, j in _lined_up(mine, other):
            if pairs.get(i) == j:
                continue
            old = back.pop(j, None)
            if old is not None and pairs.get(old) == j:
                del pairs[old]
            if i in pairs:
                back.pop(pairs[i], None)
            pairs[i], back[j] = j, i
        wanted = dict(_lined_up(mine, other))
        for i, _ in mine:
            if i not in wanted and i in pairs:
                back.pop(pairs.pop(i), None)
    # A register saved on entry and a store the look-alike lacks are both a `sw`: one is not the other changed.
    return {i: j for i, j in pairs.items() if i not in ours.stores or j not in theirs.stores
            or (ours.stores[i][1][0] == 'frame') == (theirs.stores[j][1][0] == 'frame')}


def _lined_up(mine, other):
    """[(i, j)]: the most stores of the same size paired in order, equal values first, with the fewest changes of how far they moved."""
    shapes = [[shape(s[3]) for _, s in stores] for stores in (mine, other)]
    best = [[{} for _ in range(len(other) + 1)] for _ in range(len(mine) + 1)]  # [taken of each]{the last move: (score, came from)}
    best[0][0][None] = (0, None)

    def reach(a, b, delta, score, came):
        if score > best[a][b].get(delta, (-1, None))[0]:
            best[a][b][delta] = (score, came)
    for a in range(len(mine) + 1):
        for b in range(len(other) + 1):
            for delta, (score, _) in sorted(best[a][b].items(), key=lambda x: -x[1][0])[:6]:
                if a < len(mine):
                    reach(a + 1, b, delta, score, (a, b, delta))
                if b < len(other):
                    reach(a, b + 1, delta, score, (a, b, delta))
                if a < len(mine) and b < len(other) and mine[a][1][0] == other[b][1][0]:
                    moved = other[b][1][2] - mine[a][1][2]
                    gain = (14 if shapes[0][a] == shapes[1][b] else 6) - (0 if moved == delta or delta is None and not moved else 6)
                    reach(a + 1, b + 1, moved, score + gain, (a, b, delta))
    a, b = len(mine), len(other)
    delta = max(best[a][b], key=lambda d: best[a][b][d][0])
    out = []
    while (came := best[a][b][delta][1]) is not None:
        if (a, b) == (came[0] + 1, came[1] + 1):
            out.append((mine[came[0]][0], other[came[1]][0]))
        a, b, delta = came
    return out[::-1]


def chained(body, theirs, name):
    """[the C with two assignments of zero in a row made one, `a = b = 0.0f;`], when the target stores a float zero from a
    register: GCC writes `a = 0.0f;` as an integer store of $zero, and only the second of a chain keeps the float."""
    zero = ('float', 0)
    if sum(s[0] == (4, True) and s[3] == zero for s in theirs.stores.values()) <= sum(
            s[0] == (4, True) and s[3] == zero for s in body.flow.stores.values()):
        return []
    lo, hi = (csource.find(body.source, name) or (0, len(body.source)))[:2]
    place, zeroed = r'([^=;{}\n]*[^=;{}\s!<>+\-*/&|^%])', r'\s*=\s*0(?:\.0*f?)?;'
    pattern = re.compile(r'^([ \t]*)' + place + zeroed + r'[ \t]*\n\s*' + place + zeroed, re.M)
    return [body.source[:m.start()] + f'{m[1]}{a} = {b} = 0.0f;' + body.source[m.end():]
            for m in pattern.finditer(body.source, lo, hi) for a, b in ((m[2], m[3]), (m[3], m[2]))][:6]


def opposite(test):
    one = re.fullmatch(r'((?:[^=!<>&|]|->)*)([=!])=((?:[^=!<>&|]|->)*)', test)
    return f"{one[1]}{'!' if one[2] == '=' else '='}={one[3]}" if one else f'!({test})'


def turned(source, name):
    """[the C with the `if (a) { ...; return; } rest; break;` of its switch cases written `if (!a) { rest; break; } ...; return;`]: all of
    them, then each. GCC shares the ends of two cases as far as they are the same code, and this decides what the end is."""
    lo, hi = (csource.find(source, name) or (0, len(source)))[:2]
    guard = re.compile(r'^([ \t]*)if\s*\(((?:[^(){};]|\([^(){}]*\))*)\)\s*\{([^{}]*\breturn\s*;)\s*\}((?:(?!\b(?:case|default|break)\b)[^{}])*?\bbreak\s*;)', re.M)
    edits = []
    for m in guard.finditer(regional_adapt._code_only(source), lo, hi):
        test, block, rest = (source[slice(*m.span(k))] for k in (2, 3, 4))
        edits.append((m.start(), m.end(), f'{m[1]}if ({opposite(test)}) {{{rest}\n{m[1]}}}{block}'))
    groups = ([edits] if len(edits) > 1 else []) + [[edit] for edit in edits[:4]]
    return [replace(source, group) for group in groups]


class Writer:
    def __init__(self, body, target, lines, name_at, sizes, function, flow, header='', read_text=None, within=None, resolve=None, read=None):
        self.resolve, self.read = resolve, read  # (a global's address, the bytes at one)
        self.read_text, self.within = read_text, within  # (the text at an address, the symbol it lies in)
        self.body, self.target, self.lines, self.name_at, self.function = body, target, lines, name_at, function
        self.source, self.header = body.source, header
        self.code = regional_adapt._code_only(self.source)
        self.text = self.code.split('\n')
        self.starts = [0]
        for line in self.text:
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.ours, self.theirs = body.flow, flow  # (`flow`: the target's)
        self.passed = mips_values.read(target.words, target.refs)[1]  # (which argument registers a call was given)
        self.structs = [s for s in regional_adapt.structs(self.source)][:4]
        self.sizes = sizes(self.source, self.structs) if self.structs else None
        self.signature = signature(self.source, function)
        self.span = csource.find(self.source, function) or (0, len(self.source))
        self.back = {j: i for i, j in body.pairs.items()}
        self.names, self.pointers, self.rows = {}, {}, {}
        self.members, self.declared = {}, {}
        self.packets = {}  # (stores that are part of a display-list command: twin_packets.statements)
        self._learn()

    # ---------------------------------------------------------------- the look-alike's words for the target's values

    def _line(self, i):
        """(start, text) of the C line instruction `i` of the look-alike came from."""
        n = self.lines.get(i)
        return (self.starts[n - 1], self.text[n - 1]) if n and n <= len(self.text) else (0, '')

    def _struct(self, pointer):
        """The index of the struct a pointer of the function points at, when the C defines it."""
        for k, item in enumerate(self.structs):
            if self.sizes and re.search(rf'\b{re.escape(item.type)}\s*\*\s*(?:const\s+)?{re.escape(pointer)}\b', self.code[self.span[0]:self.span[1]]):
                return k
        return None

    def _offset(self, pointer, member):
        k = self._struct(pointer)
        if k is None:
            return None
        return next((self.sizes[k][0][n][0] for n, (_, name) in enumerate(self.structs[k].members) if name == member), None)

    def _learn(self):
        if self.signature:
            self.names.update(places(self.signature[2]))
        bottom = [min((state[29][1] for state in flow.before if state and state.get(29, ('',))[0] == 'frame'), default=0)
                  for flow in (self.ours, self.theirs)]
        for i, given in self.ours.calls.items():  # a local's address: the locals sit as far above $sp in both
            for n, (lo, hi) in enumerate(self._spans(i) or ()):
                value, text = given.get(n), self.source[lo:hi].strip()
                if n < 4 and value and value[0] == 'frame' and re.fullmatch(rf'&?\s*{NAME}', text):
                    self.names.setdefault(('frame', value[1] - bottom[0] + bottom[1]), text)
        for i, j in sorted(self.body.pairs.items()):
            _, line = self._line(i)
            if i in self.ours.calls and j in self.theirs.calls:
                made = re.match(rf'\s*({NAME}(?:\s*->\s*{NAME})?)\s*=(?!=)\s*(?:\([^()]*\)\s*)?{NAME}\s*\([^;]*\)\s*;\s*$', line)
                if made:
                    self.names.setdefault(('call', j, False), made[1])
                    self.names.setdefault(('call', j, True), made[1])
                for n, (lo, hi) in enumerate(self._spans(i) or ()):
                    value, text = self.theirs.calls[j].get(n), self.source[lo:hi].strip()
                    if n < 4 and value and value[0] not in ('int', 'float', 'param', 'fparam', 'address') and re.fullmatch(rf'&?\s*{NAME}', text):
                        self.names.setdefault(value, text)
            ours, theirs = self.ours.defined.get(i), self.theirs.defined.get(j)
            made = re.match(rf'\s*({NAME})\s*=(?!=)([^;]*);\s*$', line)
            if ours and theirs and made and ours[1] and not partly(made[2], ours[1]) and theirs[1][0] in ('phi', 'def', 'load') \
                    and max((k for k, n in self.lines.items() if n == self.lines.get(i)), default=i) == i:
                self.names.setdefault(theirs[1], made[1])
            ours = self.ours.loads.get(i) or self.ours.stores.get(i)
            theirs = self.theirs.loads.get(j) or self.theirs.stores.get(j)
            if ours and theirs and ours[1][0] not in ('frame', 'address') and theirs[1][0] not in ('frame', 'address'):
                self._pointer(i, line, ours, theirs)
        self._merges()

    def _merges(self):
        """Names for what a register holds where paths meet: the counter the draft steps (`i += 1;` beside the target's own step of
        it), and the local the draft sets on each path that comes there, there or where its own paths bring the same."""
        given, mine = {}, {}
        for i, n in sorted(self.lines.items()):
            made = i in self.ours.defined and re.match(rf'\s*({NAME})\s*=(?!=)([^;]*);\s*$', self._line(i)[1])
            if made and not partly(made[2], self.ours.defined[i][1]):
                mine.setdefault(self.ours.defined[i][1], set()).add(made[1])

        def meeting(flow, at, key):
            return frozenset(outline(path.get(key)) for path in flow.paths[at].values())

        def set_there(flow, at, key, given):
            held = [given.get(path.get(key), set()) for path in flow.paths[at].values()]
            return set.intersection(*[h for h in held if h]) if any(held) else set()

        merged = {}
        for at, keys in self.ours.split.items():
            for key in keys:
                merged.setdefault(meeting(self.ours, at, key), set()).update(set_there(self.ours, at, key, mine) or {None})
        for i, j in sorted(self.body.pairs.items()):
            ours, theirs = self.ours.defined.get(i), self.theirs.defined.get(j)
            made = ours and theirs and re.match(rf'\s*({NAME})\s*(?:(?:[+-]=|=(?!=))[^;=]*|\+\+|--)\s*;\s*$', self._line(i)[1])
            if not made or max(k for k, n in self.lines.items() if n == self.lines.get(i) and k in self.ours.defined) != i:
                continue
            value = theirs[1]
            if value[0] == 'op' and value[1] == '+' and value[2][0] == 'phi' and value[2][2] == theirs[0] and value[3] == ours[1][-1] \
                    and value[3][0] == 'int' and re.match(rf'\s*{made[1]}\s*(?:[+-]=|\+\+|--|=\s*{made[1]}\s*[+-])', self._line(i)[1]):
                self.names.setdefault(value[2], made[1])
            if value[0] in ('op', 'load', 'call', 'cast') and alike_ends(value, ours[1]):
                given.setdefault(value, set()).add(made[1])
        for at, keys in self.theirs.split.items():
            for key in keys:
                held = set_there(self.theirs, at, key, given) or merged.get(meeting(self.theirs, at, key), set())
                if len(held) == 1 and None not in held and ('phi', at, key) not in self.names:
                    self.names[('phi', at, key)] = next(iter(held))

    def _pointer(self, i, line, ours, theirs):
        """The pointer an access both make goes through, and by how much the compiler's register is off it."""
        half = line
        assigned = re.match(r'([^=]*[^=!<>+\-*/&|^%])=(?!=)(.*)', line)
        if assigned:
            half = assigned[1] if i in self.ours.stores else assigned[2]
        found = re.findall(rf'(?<![\w.>])({NAME})\s*->\s*({NAME})((?:\s*\[[^\]]*\])*)', half)
        through = re.findall(rf'\*\s*({NAME}\s*->\s*{NAME})(?!\s*(?:->|\.|\[|\w))', half)
        if ours[1][0] == 'load' and through:  # `*p->list`: the member is the pointer
            if len(through) == 1 == len(found) or self.ours.loads.get(i, (0, 0, 1))[2] == 0 and len(set(through)) == 1:
                self.pointers.setdefault(theirs[1], (through[0], ours[2]))
            return
        if len(found) == 1:
            pointer, member, subscript = found[0]
            at = self._offset(pointer, member)
            if subscript and not re.fullmatch(r'\s*\[\s*\d+\s*\]', subscript):
                if at is not None and len(re.findall(r'\[', subscript)) == 1:
                    self.rows.setdefault(theirs[1], (pointer, subscript, ours[2] - at))
            elif not subscript and re.search(rf'{NAME}\s*->\s*{re.escape(member)}\s*(?!\s*(?:->|\.|\w))', half):
                self.pointers.setdefault(theirs[1], (pointer, 0 if at is None else ours[2] - at))
        elif found and len({p for p, _, _ in found}) == 1 and not any(s for _, _, s in found) and ours[1][0] in ('param', 'call', 'load'):
            self.pointers.setdefault(theirs[1], (found[0][0], 0))

    def _spans(self, i):
        """[(start, end)] of the C arguments of the call instruction `i` makes."""
        ref, n = self.body.refs.get(i), self.lines.get(i)
        if ref is None or n is None:
            return None
        for near in (n, n - 1, n - 2, n + 1):
            if 1 <= near <= len(self.text):
                found = list(re.finditer(rf'\b{re.escape(str(ref[1]))}\s*\(', self.text[near - 1]))
                if len(found) == 1:
                    quoted = ''.join('"' if c == '"' else k for c, k in zip(self.source, self.code))  # (a literal is blank in `code`)
                    return _arguments(quoted, self.starts[near - 1] + found[0].end() - 1)
        return None

    # ---------------------------------------------------------------- expressions

    def write(self, value):
        if value is None:
            raise Unwritten
        if value in self.names:
            return self.names[value]
        kind = value[0]
        if kind == 'int':
            return _text(value[1])
        if kind == 'float':
            text = _text(value[1], 'float')
            if text is None:
                raise Unwritten
            return text
        if kind == 'address':
            name = self._global(value[1])
            return f'&{name}' if not value[2] else f'(char *) &{name} + {value[2]:#x}'
        if kind == 'load':
            return self._constant(value) or self.place(value[2], value[3], value[1])
        if kind == 'cast':
            return f'({value[1]}) {self._part(value[2])}'
        if kind == 'op':
            if value[2] is None:
                return f'-{self._part(value[3])}'
            if self.arrays and value[1] == '+' and (text := self._element(value)):
                return text
            if value[1] in SWAPPED and (value[2][0] in ('int', 'float') or value[2][0] == 'load' and self._constant(value[2])):
                value = ('op', SWAPPED[value[1]], value[3], value[2])  # (`x > 2.0f`: the other way round loads the number first)
            if value[1] == '+' and value[3][0] == 'int' and value[3][1] >= 0xffff8000:
                value = ('op', '-', value[2], ('int', 0x100000000 - value[3][1]))
            left, right = (f'(char *) {self._part(side)}' if value[1] in '+-' and side[0] == 'address' else self._part(side) for side in value[2:4])
            if value[1] in '+-' and value[2][0] in ('param', 'call', 'phi', 'load') and value[3][0] == 'int' and self._points(value[2], left):
                left = f'(char *) {left}'
            return f'{left} {value[1]} {right}'
        if value in self.pointers and not self.pointers[value][1]:
            return self.pointers[value][0]
        if kind == 'phi':  # a register the paths join elsewhere in the two: the variable it holds wherever that is known
            known = {name for where in (self.names, {k: p for k, (p, off) in self.pointers.items() if not off})
                     for other, name in where.items() if other[0] == 'phi' and other[2] == value[2]}
            if len(known) == 1 and isinstance(value[2], int) and value[2] % 32 in range(16, 31):
                return known.pop()
        raise Unwritten

    def _constant(self, value):
        """The number a float load from a bare address reads (a module loaded elsewhere has its constants at such ones), or None."""
        (size, _, real), base, offset = value[1:]
        if not real or base[0] != 'int' or not self.read:
            return None
        data = bytes(self.read(base[1] + offset, size) or b'')
        if len(data) != size:
            return None
        return _text(int.from_bytes(data, 'big'), 'float') if size == 4 else repr(struct.unpack('>d', data)[0])

    arrays = False   # sums over a global's address are written as elements of rows of bytes

    def _element(self, value):
        """`&D[i][rest]` for `&D + i * K + rest`: GCC adds the address between the two products only for a subscript."""
        terms, todo = [], [value]
        while todo:
            one = todo.pop()
            if one[0] == 'op' and one[1] == '+':
                todo += [one[3], one[2]]
            else:
                terms.append(one)
        base = [t for t in terms if t[0] == 'address']
        rows = [t for t in terms if t[0] == 'op' and t[1] == '*' and t[3][0] == 'int' and t[3][1] >= 16]
        if len(base) != 1 or not rows:
            return None
        row = max(rows, key=lambda t: t[3][1])
        address, more = base[0][1], sum(t[1] for t in terms if t[0] == 'int')
        name, lead = self.within(address + base[0][2]) if self.within and isinstance(address, int) else (self.name_at(address), base[0][2])
        rows, width = f'((char (*)[{row[3][1]:#x}]) &{name})', f'[][{row[3][1]:#x}];'
        if not re.search(rf'\b{re.escape(name)}\b', self.code + self.header) and self.declared.get(name, width).endswith(width):
            self.declared[name], rows = f'extern unsigned char {name}{width}', name
        made = re.search(rf'\b{re.escape(name)}\s*\[[^\]]*\]\s*\[\s*(\w+)\s*\]\s*;', self.code + self.header)
        if made and re.fullmatch(r'\d+|0x[0-9a-fA-F]+', made[1]) and int(made[1], 0) == row[3][1]:
            rows = name
        rest = [self._part(t) for t in terms if t is not base[0] and t is not row and t[0] != 'int']
        inner = ' + '.join([*rest, *([f'{lead:#x}'] if lead else [])]) or '0'
        text = f'&{rows}[{self.write(row[2])}][{inner}]'
        return f'{text} + {more}' if more else text  # (inside the subscript the number would fold into the address)

    def _part(self, value):
        text = self.write(value)
        return text if re.fullmatch(r'[\w.]+|[\w.>-]*\w(?:\[[^\[\]]*\])?', text) or re.fullmatch(r'\(.*\)', text) and _whole(text) else f'({text})'

    def _points(self, value, text):
        return value[0] == 'address' or value in self.pointers or bool(
            re.search(rf'\*\s*{re.escape(text)}\b', self.code[self.span[0]:self.span[1]]))

    def _global(self, address, kind=None):
        name = self.name_at(address)
        if not re.search(rf'\b{re.escape(name)}\b', self.code + self.header):
            self.declared.setdefault(name, f'extern {kind or "char"} {name}{"" if kind else "[]"};')
        return name

    def place(self, base, offset, kind):
        """The C for `size` bytes at `offset` from `base`. `kind`: (size, signed, float)."""
        size, signed, real = kind
        wanted = 'float' if real and size == 4 else TYPES[size, signed]
        if base[0] == 'address':
            offset += base[2]
            fresh = not re.search(rf'\b{re.escape(self.name_at(base[1]))}\b', self.code + self.header)
            name = self._global(base[1], wanted if not offset else None)
            scalar = re.search(rf'^\s*extern\s+[\w ,]+?\b{re.escape(name)}\s*[,;]', self.code + '\n' + self.header, re.M)
            return name if not offset and (fresh or scalar) else f'*({wanted} *) ((char *) &{name} + {offset:#x})'
        if base in self.rows:
            pointer, subscript, bias = self.rows[base]
            k = self._struct(pointer)
            for n, (decl, name) in enumerate(self.structs[k].members):
                if self.sizes[k][0][n][0] == offset - bias and decl.count('[') == subscript.count('['):
                    return f'{pointer}->{name}{subscript.strip()}'
            raise Unwritten
        pointer, bias = self.pointers.get(base, (None, 0))
        if pointer is None:
            pointer = self._part(base)
        if re.fullmatch(NAME, pointer) and (k := self._struct(pointer)) is not None:
            member = self._member(k, offset - bias, size, wanted)
            if member:
                return f'{pointer}->{member}'
        return f'*({wanted} *) ((char *) {pointer} + {offset - bias:#x})'

    def _member(self, k, at, size, wanted):
        fields, whole = self.sizes[k]
        for (offset, width), (decl, name) in zip(fields, self.structs[k].members):
            if regional_adapt.FILLER.match(name):
                continue
            if offset == at and width == size:
                return name
            if offset <= at < offset + width:
                count = re.search(r'\[\s*(\w+)\s*\]\s*$', decl)
                if decl.count('[') == 1 and count and (at - offset) % size == 0 and re.fullmatch(r'\d+|0x[0-9a-fA-F]+', count[1]) \
                        and int(count[1], 0) * size == width:
                    return f'{name}[{(at - offset) // size}]'
                return None
        if at < 0 or at % min(size, 4) or any(o <= at < o + s or at <= o < at + size for o, s, _, _ in self.members.get(k, ())
                                              if (o, s) != (at, size)):
            return None
        made = f'unk{at:X}'
        while made in {name for _, name in self.structs[k].members}:  # (the look-alike's name for it, now at another offset)
            made += '_'
        self.members.setdefault(k, set()).add((at, size, wanted, made))
        return made

    # ---------------------------------------------------------------- sources

    def made(self, edits):
        """The source with the edits, and with the members and globals their expressions asked for."""
        edits = list(edits)
        for k, added in self.members.items():
            item, (fields, size) = self.structs[k], self.sizes[k]
            rows = [(decl, name, at, width) for (decl, name), (at, width) in zip(item.members, fields) if not regional_adapt.FILLER.match(name)]
            rows += [(f'{kind} {name}', name, at, width) for at, width, kind, name in added]
            rows.sort(key=lambda r: r[2])
            text = regional_adapt.relaid(item, rows, max(size, max(r[2] + r[3] for r in rows)))
            edits.append((item.match.start(), item.match.end(), text))
        if self.declared:
            at = self.signature[0] if self.signature else self.span[0]
            edits.append((at, at, '\n'.join(self.declared.values()) + '\n'))
        return replace(self.source, edits)

    def _try(self, out, write):
        """The source `write` proposes: it returns the edits, or raises Unwritten."""
        self.members, self.declared = {}, {}
        if len(out) >= LIMIT:
            return
        try:
            edits = write()
        except (Unwritten, RecursionError):
            return
        if edits and (source := self.made(edits)) != self.source and source not in out:
            out.append(source)

    def _assignment(self, i):
        """(start of the right side's edit, its end, how the edit begins, the right side) of the line store `i` came from."""
        start, line = self._line(i)
        m = re.match(r'(\s*([^=;{}]*[^=!<>+\-*/&|^%\s])\s*)([+\-*/&|^%]|<<|>>)?=(?!=)\s*([^;]*?)\s*;\s*$', line)
        if not m or re.match(r'\s*(?:if|for|while|return)\b', line) or '=' in re.sub(r'[=!<>]=', '', m[4]):
            return None
        if m[3]:
            return start + m.end(1), start + m.end(4), '= ', f'{m[2].strip()} {m[3]} ({m[4]})'
        return start + m.start(4), start + m.end(4), '', m[4]

    def _stores(self):
        """The pairs, with each store beside the one to the same member: another value is other instructions before it, and
        the alignment then pairs it with its neighbour or with nothing."""
        ours, theirs = defaultdict(list), defaultdict(list)
        for stores, out in ((self.ours.stores, ours), (self.theirs.stores, theirs)):
            for i, (kind, base, offset, _) in stores.items():
                if base[0] not in ('frame', 'address'):
                    out[kind, offset].append(i)
        moved = Counter(b[2] - a[2] for i, j in self.body.pairs.items() for a, b in
                        [(self.ours.stores.get(i) or self.ours.loads.get(i), self.theirs.stores.get(j) or self.theirs.loads.get(j))]
                        if a and b and a[1][0] not in ('frame', 'address'))
        if moved and moved.most_common(1)[0][0]:
            return dict(self.body.pairs)  # (the structs are still laid out as the look-alike's)
        same = {mine[0]: theirs[key][0] for key, mine in ours.items() if len(mine) == len(theirs[key]) == 1}
        pairs = {**{i: j for i, j in self.body.pairs.items() if j not in same.values()}, **same}
        # and the same value at the same offset of another pointer, where nothing else is left that could be it
        left = [defaultdict(list), defaultdict(list)]
        for flow, taken, out in ((self.ours, pairs, left[0]), (self.theirs, set(pairs.values()), left[1])):
            for i, (kind, base, offset, value) in flow.stores.items():
                if i not in taken and base[0] != 'frame':
                    out[kind, offset, shape(value)].append(i)
        pairs.update((mine[0], left[1][key][0]) for key, mine in left[0].items() if len(mine) == len(left[1].get(key, ())) == 1)
        return pairs

    def changed(self):
        """[(writes one edit, writes it another way)] of the stores and arguments the target computes otherwise."""
        out = []
        for i, j in sorted(self._stores().items()):
            if i in self.ours.stores and j in self.theirs.stores:
                ours, theirs = self.ours.stores[i], self.theirs.stores[j]
                if ours[0] != theirs[0] or shape(ours[3]) == shape(theirs[3]) or ours[1][0] == 'frame' or not (at := self._assignment(i)):
                    continue
                lo, hi, lead, right = at

                def grown(part, value=theirs[3], lo=lo, hi=hi, lead=lead, right=right):
                    keep, self.names = self.names, {**self.names, part: f'({right})'}
                    try:
                        return [(lo, hi, lead + self.write(value))]
                    finally:
                        self.names = keep
                # `x->flags = x->flags | 8;`: what the store replaces, in the C's words for the place it goes to
                place = (self.code[self._line(i)[0]:lo] if lead == '' else '').rstrip(' =').strip()
                held = [k for k in _parts(theirs[3]) if k[0] == 'load' and k[1][0] == theirs[0][0] and k[2:] == theirs[1:3]]
                if place and held:
                    out.append((lambda value=theirs[3], lo=lo, hi=hi, held=held[0], place=place, grown=grown: grown(held, value, lo, hi, '', place),))
                # what the C writes and more (its own words for what it has), or all of it from the target
                out.append((lambda value=theirs[3], lo=lo, hi=hi, lead=lead: [(lo, hi, lead + self.write(value))],
                            *(lambda part=part, grown=grown: grown(part) for part in inside(theirs[3], shape(ours[3]))[:3])))
            elif i in self.ours.calls and j in self.passed and j in self.theirs.calls:
                spans, line = self._spans(i), self.lines.get(i)
                if spans == [] and self.passed[j] and line:  # (a call an edit added by name alone)
                    called = re.escape(str(self.body.refs[i][1]))
                    if m := re.search(rf'\b{called}\s*\(\s*\)', self.text[line - 1]):
                        lo, hi = (self.starts[line - 1] + at for at in m.span())
                        out.append((lambda j=j, lo=lo, hi=hi: [(lo, hi, self._statement(j)[:-1])],))
                for n, (lo, hi) in enumerate(spans or ()):
                    ours, theirs = self.ours.calls[i].get(n), self.theirs.calls[j].get(n)
                    text = theirs and self._literal(theirs, lo, hi)
                    if text and text != self.source[lo:hi].strip():
                        out.append((lambda lo=lo, hi=hi, text=text: [(lo, hi, ' ' * (self.source[lo:lo + 1] == ' ') + text)],))
                        continue
                    if n not in self.passed[j] or theirs is None or ours is None or shape(ours) == shape(theirs) and ours[0] != 'param' or theirs == ours:
                        continue
                    out.append((*self._where_made(self.code[lo:hi].strip(), lo, ours, theirs),
                                lambda value=theirs, lo=lo, hi=hi: [(lo, hi, ' ' * (self.code[lo:lo + 1] == ' ') + self.write(value))]))
        return out

    def through(self):
        """[(writes a store through the pointer the target's goes through)]: `child->frame = n;` where the look-alike has `actor->frame = n;`."""
        out = []
        for i, j in sorted(self._stores().items()):
            ours, theirs = self.ours.stores.get(i), self.theirs.stores.get(j)
            if not ours or not theirs or ours[0] != theirs[0] or 'frame' in (ours[1][0], theirs[1][0]) or not (at := self._assignment(i)):
                continue
            left = self._line(i)[0]
            place = self.code[left:at[0]]
            if at[2] or shape(ours[1]) == shape(theirs[1]) and (ours[1][0] != 'load' or ours[1][3] == theirs[1][3]) or not place.rstrip().endswith('='):
                continue
            (size, real), base, offset, _ = theirs
            out.append((lambda left=left, end=at[0], base=base, offset=offset, kind=(size, True, real): [(left, end, f'{self.place(base, offset, kind)} = ')],))
        return out

    def addends(self):
        """[(writes every number added to a global's address in an argument as the target's)]: `f(buf + 0x420, buf + 0x498)`. The compiler
        keeps `buf + 0x420` in a register and makes the second from it, so its instruction holds neither number."""
        edits = []
        for i, j in sorted(self._stores().items()):
            for n, (lo, hi) in enumerate(self._spans(i) or ()) if i in self.ours.calls and j in self.theirs.calls else ():
                ours, theirs = self.ours.calls[i].get(n), self.theirs.calls[j].get(n)
                if not ours or not theirs or ours[0] != 'address' or theirs[0] != 'address' or not isinstance(theirs[1], int) or not ours[2]:
                    continue
                base = self.resolve(ours[1]) if self.resolve and isinstance(ours[1], str) else None
                if base is None or not -0x8000 <= (added := theirs[1] + theirs[2] - base) < 0x8000 or added == ours[2]:
                    continue
                for literal in literal_text.literals(self.source[lo:hi]):
                    scale = ours[2] // literal[5] if literal[5] and ours[2] % literal[5] == 0 else 0
                    text = literal_text._written(literal, added // scale) if scale in (1, 2, 4, 8) and added % scale == 0 else None
                    if text is not None:
                        edits.append((lo + literal[0], lo + literal[1], text))
                        break
        return [(lambda: edits,)] if edits else []

    def _where_made(self, name, before, ours, theirs):
        """[writes what the target adds to a local the call is passed where the C sets it]: `b = (0.5f - r()) * 0.5f;`"""
        made = [m for m in re.finditer(rf'(?<![\w.>]){name}\s*=(?!=)\s*([^;]*);', self.code[:before]) if m.start() >= self.span[0]] \
            if re.fullmatch(NAME, name) else []
        if not made:
            return []
        lo, hi = made[-1].span(1)

        def grown(part):
            keep, self.names = self.names, {**{k: v for k, v in self.names.items() if v != name}, part: f'({self.source[lo:hi]})'}
            try:
                return [(lo, hi, self.write(theirs))]
            finally:
                self.names = keep
        return [lambda part=part: grown(part) for part in inside(theirs, shape(ours))[:2]]

    def _literal(self, value, lo, hi):
        """The text at the address the target passes, where the C passes a literal."""
        if value[0] == 'address' and isinstance(value[1], int) and self.source[lo:hi].strip().startswith('"') and self.read_text:
            return self.read_text(value[1] + value[2])
        return None

    def missing(self):
        """([writes a run of the target's own instructions as statements, with the guards around them], [writes one of them])"""
        runs, run, blocks, joined, singles = [], [], [], [], []
        self.near = []
        words, have = self.target.words, {*self.back, *self._stores().values()}
        for j in range(len(words) + 1):
            if j < len(words) and j not in have:
                run.append(j)
            elif run and not (j < len(words) and words[j] == 0):  # (a nop both have doesn't part them)
                runs.append((run[0], run[-1] + 1))
                run = []
        parts = []
        for lo, hi in runs:  # (a jump ends an arm: what follows it is reached from elsewhere)
            for j in range(lo, hi - 2):
                if words[j] >> 26 == 2:
                    parts.append((lo, j + 2))
                    lo = j + 2
            parts.append((lo, hi))
        for lo, hi in parts:
            spots = self._spots(lo, hi)
            if lo > 1 and words[lo - 2] >> 26 == 2 and any(words[k] >> 26 == 2 for k in (hi - 2, hi - 1) if k >= lo):
                blocks.append([lambda lo=lo, hi=hi: self._otherwise(lo, hi)])
                continue  # (an arm of its own)
            if lo > 1 and words[lo - 2] >> 26 == 2:
                blocks.append([lambda lo=lo, hi=hi: self._otherwise(lo, hi)])
            blocks.append([lambda lo=lo, hi=hi, at=at: self._block(lo, hi, at) for at in spots])
            if blocks[-1]:
                self.near.append((lo, hi, blocks[-1]))
            joined.append([lambda lo=lo, hi=hi, at=at: self._joined(lo, hi, at) for at in spots])
            for j in range(lo, hi):
                if (j in self.theirs.stores or j in self.theirs.calls) and self.packets.get(j, True):
                    singles.append([lambda j=j, at=at: [(self.starts[at - 1], self.starts[at - 1], self._statement(j) + '\n')]
                                    for at in self._spots(j, j + 1)] + ([lambda j=j: self._leaving(j)] if j in self.theirs.stores else []))
        return [b for b in blocks if b], [j for j in joined if j], [s for s in singles if s]

    def together(self, *groups):
        """Writes every edit of the groups that can be written, the first of two on the same text."""
        edits = []
        for one in (write for group in groups for write in group):
            keep = {k: set(v) for k, v in self.members.items()}, dict(self.declared)
            try:
                more = one()
            except Unwritten:
                self.members, self.declared = keep
                continue
            if not any(lo < b and a < hi for lo, hi, _ in edits if lo < hi for a, b, _ in more):
                edits += more
        return edits

    def _spots(self, lo, hi):
        """The C lines a target run may go before: the one after what precedes it, the one of what follows."""
        if hi == lo + 1 and lo and self.target.words[lo - 1] >> 26 == 3 and lo in self.theirs.stores:
            lo, hi = lo - 1, lo - 1  # (a store in a call's slot is before the call)
        last = self.code.count('\n', 0, self.span[1] - 1) + 1
        first = self.code.count('\n', 0, self.code.find('{', self.span[0])) + 2
        if hi == lo + 1 and lo > 1 and self.target.words[lo - 1] >> 26 == 2 and lo in self.theirs.stores:
            # In a jump's slot: with what comes before the jump. That is a call it shares with another arm when all that is left here is the
            # call's arguments: the store is then ahead of it.
            line = next((self.lines[self.back[k]] for k in range(lo - 2, -1, -1) if self.back.get(k) in self.lines), None)
            return [n for n in (line, line + 1) if first <= n <= last and not self._past(n)] if line else []
        after = next((self.lines[self.back[k]] for k in range(hi, len(self.target.words)) if self.back.get(k) in self.lines), None)
        before = next((self.lines[self.back[k]] + 1 for k in range(lo - 1, -1, -1) if self.back.get(k) in self.lines), None)
        words = self.target.words  # (a jump right after belongs to what comes before; right before, to neither)
        if any(0 <= k < len(words) and words[k] >> 26 == 2 for k in (hi - 2, hi - 1, hi)) and before:
            after = before
        elif 1 < lo < len(words) + 2 and words[lo - 2] >> 26 == 2 and after:  # (a branch may go past the last instruction)
            before = after
        return [n for n in dict.fromkeys((before, after, last if after is None else None)) if n and first <= n <= last and not self._past(n)]

    def _past(self, n):
        """Whether what is written before line `n` would never run: the line above it leaves."""
        return n > 1 and bool(re.fullmatch(r'\s*(?:break|continue|return\b[^;]*|goto\s+\w+)\s*;\s*', self.text[n - 2]))

    def guarded(self):
        """[(puts a statement both have under the test only the target makes before it: as an `if`, as the `else if` of the one above)]"""
        out = []
        for j, (condition, goes) in sorted(self.theirs.tests.items()):
            if j in self.back or self._tested(condition) or goes <= j:
                continue
            k = next((k for k in range(j + 1, min(j + 8, len(self.target.words))) if k in self.theirs.stores or k in self.theirs.calls), None)
            line = self.lines.get(self.back.get(k))
            if line and line > 1 and self._past(line + 1):
                line -= 1  # (a store in the slot of the `break;` below it)
            if line is None or not re.fullmatch(r'[^{}]*;\s*', self.text[line - 1]) or re.match(r'\s*(?:if|else|for|while|case)\b', self.text[line - 1]):
                continue
            lo, hi = self.starts[line - 1], self.starts[line] - 1
            above = self.code[:lo].rstrip()
            chained = above.endswith('}') and re.search(r'\bif\s*\([^{}]*\)\s*$', self.code[:_opening(self.code, len(above) - 1)])
            for lead in (['else ', ''] if chained else ['']):
                out.append([lambda lo=lo, hi=hi, lead=lead, condition=condition, j=j: [
                    (lo, hi, f'{lead}if ({self._held(j, lambda: self.write(negated(condition)))}) {{\n{self.source[lo:hi].strip()}\n}}')]])
        return out[:8]

    def _held(self, j, write):
        """What `write` gives when a value stored before `j` is read from where it was stored: after `x->n++`, `x->n + 1` is `x->n`."""
        keep, self.names = self.names, dict(self.names)
        for k, ((size, real), base, offset, value) in sorted(self.theirs.stores.items()):
            if k < j and base[0] != 'frame' and value and value[0] == 'op' and any(
                    p[0] == 'load' and p[1][0] == size and p[2:] == (base, offset) for p in _parts(value)):
                try:
                    self.names[value] = self.place(base, offset, (size, True, real))
                except Unwritten:
                    continue
        try:
            return write()
        finally:
            self.names = keep

    def swapped(self):
        """[(puts a store ahead of the call on the line above)]: where two arms share the end of a call, what the first stores is in the
        slot of its jump to it, past the call of the look-alike it is lined up with."""
        out = []
        first, last = (self.code.count('\n', 0, at) + 1 for at in self.span)
        for n in range(first + 2, min(last, len(self.text)) + 1):
            above, line = self.text[n - 2], self.text[n - 1]
            if re.fullmatch(rf'\s*{NAME}\s*\([^{{}};]*\);\s*', above) and re.fullmatch(r'[^{};=]*[^{};=!<>]=(?!=)[^{};]*;\s*', line) and '(' not in line.split('=', 1)[1]:
                a, b = self.starts[n - 2], self.starts[n - 1]
                out.append([lambda a=a, b=b, end=self.starts[n]: [(a, end - 1, f'{self.source[b:end - 1]}\n{self.source[a:b - 1]}')]])
        return out[:12]

    def shifted(self):
        """[(moves a store this fit wrote a few lines up or down)]: the scheduler moved it, and a jump's slot belongs to either side.
        What was written here stands at the start of its line."""
        out = []
        first, last = (self.code.count('\n', 0, at) + 1 for at in self.span)
        for n in range(first + 1, min(last, len(self.text)) + 1):
            if not re.fullmatch(r'[^\s{};=][^{};=]*[^{};=!<>]=(?!=)[^{};]*;\s*', self.text[n - 1]):
                continue
            text, line = self.source[self.starts[n - 1]:self.starts[n] - 1], (self.starts[n - 1], self.starts[n])
            for to in (n - 1, n + 2, n - 2, n + 3, n - 3):
                between = self.code[slice(*sorted((self.starts[to - 1], self.starts[n - 1 if to < n else n])))] if first < to <= last else '}'
                if '{' not in between and '}' not in between and not self._past(to):
                    out.append([lambda text=text, line=line, to=to: [(*line, ''), (self.starts[to - 1], self.starts[to - 1], text + '\n')]])
        return out[:16]

    def escapes(self):
        """[(leaves early when a call's result is one the look-alike doesn't check)]: `if (load(...) == 0) { p->state = 1; return; }`."""
        out = []
        if not self.signature or not re.search(r'\bvoid$', re.sub(rf'\s*\b{re.escape(self.function)}\b.*', '', self.signature[1], flags=re.S)):
            return []
        for j, (condition, _) in sorted(self.theirs.tests.items()):
            call = next((v for v in _parts(condition) if v[0] == 'call'), None)
            line = call and j not in self.back and self.lines.get(self.back.get(call[1]))
            if not line or self._tested(condition):
                continue
            m = re.fullmatch(rf'\s*(?:({NAME})\s*=\s*)?({NAME}\s*\(.*\))\s*;\s*', self.text[line - 1])
            stores = m and self.theirs.way_out(j, True)
            if m and stores is None:
                condition, stores = negated(condition), self.theirs.way_out(j, False)
            if stores is None or not m or len(stores) > 2:
                continue
            at, end = self.starts[line - 1], self.starts[line] - 1
            made = self.source[at + m.start(2):at + m.end(2)]
            after = re.fullmatch(rf'(\s*){NAME}\s*\([^=]*\)\s*;\s*', self.text[line]) if m[1] and line < len(self.text) else None

            def write(keeps, passes, condition=condition, call=call, stores=stores, made=made, at=at, end=end, line=line, name=m[1], after=after):
                keep, self.names = self.names, {**self.names, call: name if keeps else made}
                try:
                    left = ''.join(f'{self.place(base, offset, (size, True, real))} = {self.write(value)};\n' for (size, real), base, offset, value in stores)
                    test = f'if ({self.write(condition)}) {{\n{left}return;\n}}'
                finally:
                    self.names = keep
                edits = [(end, end, '\n' + test)] if keeps else [(at, end, test)]
                return edits + ([(self.starts[line] + after.end(1), self.starts[line] + after.end(1), f'{name} = ')] if passes else [])
            ways = [lambda write=write: write(False, True)] if after else []  # (the result kept is the next call's)
            out.append([*ways, *([lambda write=write: write(True, False)] if m[1] else []), lambda write=write: write(False, False)])
        return out[:4]

    def kept(self):
        """[(stores the result of a call whose result the look-alike drops, where the target does)]: `p->scale = makeScale(a, b);`"""
        out = []
        for j, ((size, real), base, offset, value) in sorted(self.theirs.stores.items()):
            line = value and value[0] == 'call' and base[0] != 'frame' and j not in self.back and self.lines.get(self.back.get(value[1]))
            m = line and re.fullmatch(rf'(\s*){NAME}\s*\([^=]*\)\s*;\s*', self.text[line - 1])
            if m:
                at = self.starts[line - 1] + m.end(1)
                out.append([lambda at=at, base=base, offset=offset, kind=(size, True, real): [(at, at, f'{self.place(base, offset, kind)} = ')]])
        return out

    def _leaving(self, j):
        """The statement before every early `return;`: GCC keeps one copy of what the ways out share (`obj->state = 0; return;`)."""
        text = self._statement(j)
        place = text.split(' = ')[0]
        edits = [(at, at, text + '\n') for at, before in self._ways_out() if not before.startswith(f'{place} = ')]
        if not edits:
            raise Unwritten
        return edits

    def _ways_out(self):
        """[(where an early `return;`, or a `goto` to one, begins its line, the statement above it)]"""
        out = []
        for m in re.finditer(r'^[ \t]*(return|goto\s+\w+)\s*;[ \t]*$', self.code[self.span[0]:self.span[1]], re.M):
            at = self.span[0] + m.start()
            before = self.code[self.span[0]:at].rstrip().split('\n')[-1].strip()
            if re.search(r'[{:;]$', before) and (m[1] == 'return' or re.search(rf'\b{m[1].split()[-1]}\s*:\s*return\s*;', self.code)):
                out.append((at, before))
        return out

    def exits(self):
        """[(rewrites what an `if` that leaves the function stores first)], where the target's way out stores something else."""
        out, done = [], set()
        for i, (test, _) in sorted(self.ours.tests.items()):
            line, j = self.lines.get(i), self.body.pairs.get(i)
            if j not in self.theirs.tests or not same(test, self.theirs.tests[j][0]):  # (a branch turned round pairs with nothing)
                alike = [k for k, (other, _) in self.theirs.tests.items() if same(test, other)]
                j = alike[0] if len(alike) == 1 and sum(same(test, t) for t, _ in self.ours.tests.values()) == 1 else None
            if j is None or not line or line in done:
                continue
            turned = shape(self.theirs.tests[j][0]) == shape(negated(test))
            m = re.match(r'\s*if\s*\((.*)\)\s*\{\s*$', self.text[line - 1])
            if not m or (end := _closing(self.code, self.starts[line - 1] + m.end() - 1)) < 0:
                continue
            start = self.starts[line - 1] + m.end()
            block, stop = self.code[start:end - 1], end - 1
            if '{' in block:
                continue
            if not re.search(r'\b(?:return|goto\s+\w+)\s*;\s*$', block):  # (`if (a) { ...; break; } ...; return;`)
                after = re.match(r'(?:(?!\b(?:case|default|break)\b)[^{}])*?\breturn\s*;', self.code[end:])
                if not re.search(r'\bbreak\s*;\s*$', block) or not after:
                    continue
                start, stop = end, end + after.end()
            sides = [(self.ours.way_out(i, taken), self.theirs.way_out(j, taken != turned)) for taken in (True, False)]
            other = []
            if [ours is None for ours, _ in sides] == [theirs is not None for _, theirs in sides]:  # (it leaves on the other side)
                lo, hi = (self.starts[line - 1] + at for at in m.span(1))
                other = [(lo, hi, opposite(self.source[lo:hi]))]
                sides = [(ours, sides[1 - n][1]) for n, (ours, _) in enumerate(sides)]
            for ours, theirs in sides:
                if theirs is None or ours is None or not other and [s[:1] + s[2:] for s in ours] == [s[:1] + s[2:] for s in theirs]:
                    continue
                if any(s[1][0] == 'frame' for s in theirs):
                    continue
                done.add(line)
                out.append([lambda lo=start, hi=stop, stores=theirs, other=other: [*other, (lo, hi, '\n' + ''.join(
                    f'{self.place(base, offset, (size, True, real))} = {self.write(value)};\n'
                    for (size, real), base, offset, value in stores) + 'return;\n')]])
        return out

    def leaving_values(self):
        """[(writes the number set on one way out as another the target sets there)]: they share the store, so no pair says which."""
        ways, held = defaultdict(list), defaultdict(set)
        for i, (kind, base, offset, value) in self.ours.stores.items():
            line = self.lines.get(i)
            if line and base[0] != 'frame':
                held[self.text[line - 1].split('=')[0].strip()].update(
                    s[3][1] for s in self.theirs.stores.values() if s[0] == kind and s[2] == offset and s[3] and s[3][0] == 'int')
                held[self.text[line - 1].split('=')[0].strip()].update(
                    v for s in self.theirs.stores.values() if s[0] == kind and s[2] == offset and s[3] and s[3][0] == 'phi'
                    for v in self._set_to())
        for at, before in self._ways_out():
            m = re.fullmatch(r'(.*\S)\s*=\s*(-?\w+)\s*;', before)
            if not m or m[1] not in held or not re.fullmatch(r'-?\d+|0x[0-9a-fA-F]+', m[2]):
                continue
            end = self.code.rindex(before, 0, at) + len(before)
            for value in sorted(held[m[1]] - {int(m[2], 0)}):
                ways[m[1], value].append((end - 1 - len(m[2]), end - 1, _text(value)))
        groups = []
        for edits in ways.values():
            groups += [[edit] for edit in edits]
            groups += [[e for e in edits if e is not left] for left in ([None, *edits] if len(edits) > 2 else [None]) if len(edits) > 1]
        return [[lambda group=group: group] for group in groups[:16]]

    def dropped(self):
        """[(removes an `if` and what it guards, removes only the `if`)], for a test the target doesn't make."""
        out = []
        for i, (test, _) in self.ours.tests.items():
            line = self.lines.get(i)
            if i in self.body.pairs or not line or sum(same(test, t) for t, _ in self.theirs.tests.values()) >= sum(
                    same(test, t) for t, _ in self.ours.tests.values()):
                continue
            m = re.match(r'\s*if\s*\(.*\)\s*\{\s*$', self.text[line - 1])
            if m and (end := _closing(self.code, self.starts[line - 1] + m.end() - 1)) > 0 and not re.match(r'\s*else\b', self.code[end:]):
                lo, hi, opening = self.starts[line - 1], end, self.starts[line - 1] + m.end()
                out.append([lambda lo=lo, hi=hi: [(lo, hi, '')], lambda lo=lo, hi=hi, opening=opening: [(lo, opening, ''), (hi - 1, hi, '')]])
        return out[:4]

    def _set_to(self):
        """The small numbers the target puts in $v0 and $v1 on their way to a store the paths share."""
        words = self.target.words
        return {made[1] for j, (register, made) in self.theirs.defined.items() if register in (2, 3) and made and made[0] == 'int'
                and -1 <= made[1] < 16 and not (j + 1 < len(words) and words[j + 1] >> 26 in (4, 5, 20, 21) and reads(words[j + 1], register))}

    def _tested(self, condition):
        """Whether the C makes this test already, in instructions the alignment paired with nothing."""
        return any(i not in self.body.pairs and same(condition, test) for i, (test, _) in self.ours.tests.items())

    def _statement(self, j):
        if j in self.packets:
            return self.packets[j]() if self.packets[j] else ''
        if j in self.theirs.stores:
            (size, real), base, offset, value = self.theirs.stores[j]
            if base[0] == 'frame':
                raise Unwritten
            return f'{self.place(base, offset, (size, True, real))} = {self.write(value)};'
        name = self.name_at(self.target.refs[j][1], True) if j in self.target.refs else None
        if name is None:
            raise Unwritten
        given, known = self.passed.get(j, {}), self._takes(name)
        # (the look-alike's callee renamed: how many it was given says nothing once the target sets one register more)
        if known is not None and known < 4 and all(n in given for n in range(known + 1)) and not self._declares(name):
            known = next((n for n in range(4) if n not in given), 4)
        out = []
        for n in range(min(max(given, default=-1) + 1, 4) if known is None else min(known, 4)):
            try:
                out.append(self.write(self.theirs.calls[j].get(n) or given.get(n)))
            except Unwritten:
                if known is not None:
                    raise
                break  # (a register set for something else long before the call)
        for n in range(4, known or 0):  # (on the stack, where only a declaration says how many there are)
            out.append(self.write(self.theirs.calls[j].get(n)))
        return f"{name}({', '.join(out)});"

    def _declares(self, name):
        """Whether a declaration says what a function takes: `f();` does not."""
        return bool(re.search(rf'^[ \t]*(?!return\b)[A-Za-z_][\w \t*]*[ \t*]{re.escape(name)}\s*\(\s*[^\s)]', regional_adapt._code_only(self.header) + '\n' + self.code, re.M))

    def _takes(self, name):
        """How many arguments a function is declared or called with, or None."""
        for text in (self.code, regional_adapt._code_only(self.header)):
            for m in re.finditer(rf'\b{re.escape(name)}\s*\(', text):
                spans = _arguments(text, m.end() - 1)
                if spans and text[slice(*spans[-1])].strip() == '...':
                    return None  # (each call its own number)
                if spans and text[slice(*spans[0])].strip() != 'void':
                    return len(spans)
        return None

    def _block(self, lo, hi, at):
        """The run as C before line `at`; a branch past its end closes before the line it goes to."""
        out, closes, tests, wraps = [], {}, [], []

        def flush():
            if tests:
                out.append('if (' + ' && '.join(self._part(t) if len(tests) > 1 else self.write(t) for t in tests) + ') {')
                closes[tests_end[0]] = closes.get(tests_end[0], 0) + 1
                tests.clear()
        tests_end = [0]
        j = lo
        while j < hi:
            for _ in range(closes.pop(j, 0)):
                flush()
                out.append('}')
            if self.target.words[j] >> 26 == 2:
                slot = self.theirs.stores.get(j + 1)
                if slot and (j + 1 < hi or self.ours.stores.get(self.back.get(j + 1), slot)[3] != slot[3]):  # (paired, with one of another value)
                    flush()
                    out.append(self._statement(j + 1))
                if j + 2 < hi:
                    raise Unwritten
                break
            if j in self.theirs.tests:
                condition, goes = self.theirs.tests[j]
                if goes <= j + 1 or self._tested(condition):
                    raise Unwritten
                if likely(self.target.words[j]):  # (the slot runs only when the branch is taken)
                    if goes == j + 2 and j + 1 in self.theirs.stores:
                        flush()
                        out.append(f'if ({self.write(condition)}) {{\n{self._statement(j + 1)}\n}}')
                        j += 2
                        continue
                elif j + 1 < hi and (j + 1 in self.theirs.stores or j + 1 in self.theirs.calls):
                    flush()
                    out.append(self._statement(j + 1))
                if tests and tests_end[0] != goes:
                    flush()
                tests_end[0] = goes
                tests.append(negated(condition))
                j += 2
                continue
            if j in self.theirs.stores and self.theirs.stores[j][1][0] != 'frame' or j in self.theirs.calls:
                flush()
                out.append(self._statement(j))
            j += 1
        flush()
        out = [line for line in out if line]
        if not out:
            raise Unwritten
        spot = self.starts[at - 1]
        edits = []
        for goes, count in sorted(closes.items()):
            if goes <= hi or not any(k in self.back for k in range(hi, min(goes, len(self.target.words)))):
                out += ['}'] * count
            else:
                wraps.append((goes, count))
        for goes, count in wraps:
            line = next((n for n in self._spots(goes, goes) if n > at), None)
            if line is None or self.code[spot:self.starts[line - 1]].count('{') != self.code[spot:self.starts[line - 1]].count('}'):
                raise Unwritten
            edits.append((self.starts[line - 1], self.starts[line - 1], '}\n' * count))
        return [(spot, spot, '\n'.join(out) + '\n'), *edits]

    def _otherwise(self, lo, hi):
        """The run as the `else` of the `if` that ends just before it."""
        line = next((self.lines[self.back[k]] for k in range(lo - 1, -1, -1) if self.back.get(k) in self.lines), None)
        if line is None:
            raise Unwritten
        depth = 0
        for at in range(self.starts[line - 1], self.span[1]):
            depth += (self.code[at] == '{') - (self.code[at] == '}')
            if depth < 0:
                if re.match(r'\s*else\b', self.code[at + 1:]) or re.search(r'\bswitch\s*\([^{}]*\)\s*$', self.code[:_opening(self.code, at)]):
                    raise Unwritten
                (_, _, text), *rest = self._block(lo, hi, line)
                if rest:
                    raise Unwritten
                return [(at + 1, at + 1, ' else {\n' + text + '}')]
        raise Unwritten

    def placed(self):
        """[(writes each store's place as the paired one of the target's)], when the two bodies store the same things in the same order:
        a rotation about another axis is the look-alike's matrix with its elements in other places."""
        edits, pairs = {}, self.body.plain or self.body.pairs
        for i, j in pairs.items():
            ours, theirs = self.ours.stores.get(i), self.theirs.stores.get(j)
            if not ours or not theirs or ours[1][0] == 'frame' or theirs[1][0] == 'frame':
                continue
            line = self.lines.get(i)
            if ours[0] != theirs[0] or not line or line in edits:
                return []
            m = re.match(r'\s*([^=;{}]*[^=!<>+\-*/&|^%\s])\s*=(?!=)[^=;]*;\s*$', self.text[line - 1])
            if not m:
                return []
            row = re.search(r'\[\s*(\d+)\s*\]$', m[1])
            apart = theirs[2] - ours[2]
            if row and apart % ours[0][0] == 0 and int(row[1]) + apart // ours[0][0] >= 0:
                text = f'{m[1][:row.start()]}[{int(row[1]) + apart // ours[0][0]}]'
            elif apart:
                return []
            else:
                text = m[1]
            edits[line] = (self.starts[line - 1] + m.start(1), self.starts[line - 1] + m.end(1), text)
        changed = [e for e in edits.values() if self.source[e[0]:e[1]] != e[2]]
        return [[lambda: changed]] if changed else []

    def moved(self):
        """[(writes a store both have where the target has it)]"""
        out, same = [], self._stores()
        theirs = [(j, s) for j, s in sorted(self.theirs.stores.items())
                  if s[1][0] != 'frame' and (j not in self.back or same.get(self.back[j]) != j)]
        for i, (size, base, offset, value) in sorted(self.ours.stores.items()):
            at = self.lines.get(i)
            if self.body.pairs.get(i, -1) == same.get(i) or base[0] == 'frame' or not at or not self._assignment(i):
                continue
            j = next((j for j, s in theirs if s[0] == size and s[2] == offset and shape(s[3]) == shape(value)), None)
            if j is not None:
                line = (self.starts[at - 1], self.starts[at] - 1)
                out.append([lambda j=j, spot=spot, line=line: [(*line, ''), (self.starts[spot - 1], self.starts[spot - 1],
                                                                              self.source[slice(*line)].strip() + '\n')]
                            for spot in self._spots(j, j + 1) if spot not in (at, at + 1)])
        return [ways for ways in out if ways]

    def unwanted(self):
        """[(removes a store to a member the target never sets)], once the members lie where the target has them."""
        held = {(s[0], s[2]) for s in self.theirs.stores.values()}
        if len(held) < 4 or self._stores() == self.body.pairs and any(i in self.body.pairs and s[2] != self.theirs.stores.get(
                self.body.pairs[i], (0, 0, s[2]))[2] for i, s in self.ours.stores.items() if s[1][0] != 'frame'):
            return []
        lines = {self.lines[i] for i, (size, base, offset, _) in self.ours.stores.items()
                 if i in self.lines and base[0] not in ('frame', 'address') and (size, offset) not in held and self._assignment(i)}
        return [[lambda n=n: [(self.starts[n - 1], self.starts[n] - 1, '')]] for n in sorted(lines)]

    def _joined(self, lo, hi, at):
        """A guard of the target's before a block the C reaches by an `if` of its own: one more way in (`if (a || b) {`)."""
        tests = [j for j in range(lo, hi) if j in self.theirs.tests]
        if len(tests) != 1 or any(j in self.theirs.calls or j in self.theirs.stores for j in range(lo, hi)):
            raise Unwritten
        test = negated(self.theirs.tests[tests[0]][0])
        condition = self.write(test)
        if any(same(test, t) for i, (t, _) in self.ours.tests.items() if self.lines.get(i) in (at, at - 1, at - 2)):
            raise Unwritten  # (that line tests it already)
        for n in range(at, max(at - 3, 1), -1):
            m = re.match(r'(\s*)if\s*\((.*)\)\s*\{\s*$', self.text[n - 1])
            if not m:
                continue
            outer = '\n'.join(self.text[max(n - 3, 0):n - 1])
            found = re.search(rf'if\s*\(\s*({NAME})\s*(?:==\s*(?:0|NULL)\s*)?\)\s*\{{\s*\1\s*=\s*([^;=]*);\s*$', outer)
            null = re.fullmatch(rf'!?\s*({NAME})\s*(?:[!=]=\s*(?:0|NULL))?', m[2].strip())
            end = _closing(self.code, self.starts[n - 1] + m.end() - 1)
            if found and null and null[1] == found[1] and end > 0:
                rest = re.match(r'\s*\}', self.code[end:])
                if rest:  # `if (p == 0) { p = find(); if (p == 0) { ... } }`: both ways to the same test
                    start = self.starts[max(n - 3, 0)] + found.start()
                    called = self.source[self.starts[max(n - 3, 0)] + found.start(2):self.starts[max(n - 3, 0)] + found.end(2)]
                    return [(start, self.starts[n] - 1, f'if (({found[1]} == 0 && ({found[1]} = {called}) == 0) || {condition}) {{'),
                            (end, end + rest.end(), '')]
            lo_ = self.starts[n - 1] + m.start(2)
            return [(lo_, lo_ + len(m[2]), f'({self.source[lo_:lo_ + len(m[2])]}) || {condition}')]
        raise Unwritten

    def returned(self):
        """The function returning what the target leaves in $v0, where the C returns nothing."""
        if not self.signature or not re.search(r'\bvoid$', self.signature[1]):
            return []
        values = {v0 for v0, _ in self.theirs.returns.values()}
        value = next(iter(values)) if len(values) == 1 else None
        setters = [j for j, (register, made) in self.theirs.defined.items() if register == 2 and made == value and j not in self.back]
        if not setters or value is None or value[0] in ('phi', 'def', 'high') or any(
                reads(self.target.words[j], 2) for j in range(max(setters) + 1, len(self.target.words))):  # (a constant on its way to a store)
            return []
        out = []

        def write():
            text = self.write(value)
            kind = next((k for n, k in self.signature[2] if n == text), 'int')
            end = self.code.rindex('}', 0, self.span[1])
            edits = [(end, end, f'return {text};\n')]
            star = kind.endswith('*')
            for m in re.finditer(rf'\bvoid(\s+){re.escape(self.function)}\s*\(', self.code):
                edits.append((m.start(), m.end(1), (kind.replace('const', '').strip() + ('' if star else ' '))))
            return edits
        self._try(out, write)
        return out

    def straight(self):
        """[the function written from the target alone, under the look-alike's names], when nothing in it branches: its stores and
        calls in order, with a local for each value used twice where the target computes it."""
        flow = self.theirs
        if flow.tests or not self.signature or self.ours.tests or len(self.target.words) > 300 or len(flow.returns) != 1:
            return []
        events = {i: ('store', i) for i, s in flow.stores.items() if s[1][0] != 'frame'}
        events.update({(i - .5): ('call', i) for i in flow.calls})
        uses, first = Counter(), {}

        def seen(value):
            if not isinstance(value, tuple) or not value or value[0] not in ('op', 'cast', 'load', 'call'):
                return
            uses[value] += 1
            if value[0] == 'call':
                return
            if uses[value] == 1:
                for part in value[2:]:
                    seen(part)
        for i, (kind, base, _, value) in flow.stores.items():
            if base[0] != 'frame':
                seen(value), seen(base)
        for given in flow.calls.values():
            for value in given.values():
                seen(value)
        for i, (register, value) in sorted(flow.defined.items()):
            first.setdefault(value, (i, register))
        returned = None if re.fullmatch(r'(?:static\s+)?void', re.sub(rf'\s*\b{re.escape(self.function)}\b.*', '', self.signature[1], flags=re.S)) else next(iter(flow.returns.values()))[0]
        kinds = {}
        for value, n in uses.items():
            if n > 1 and value in first and value[0] != 'call':
                at, register = first[value]
                kinds[value] = 'float' if register >= FLOATS else 'int'
                events[at - .25] = ('local', value)
        opening = self.code.find('{', self.signature[3][1])
        if opening < 0 or len(kinds) > 24 or any(k[0] == 'frame' for k in self.names):
            return []

        def write():
            keep, through, lines, named = self.names, self.pointers, [], {}
            # (the look-alike's own locals are gone with its body)
            self.names, self.pointers = ({k: v for k, v in known.items() if k[0] in ('param', 'fparam', 'frame')} for known in (keep, through))
            try:
                for _, (what, which) in sorted(events.items()):
                    if what == 'local':
                        text = self.write(which)
                        named[which] = f'v{len(named)}'
                        self.names[which] = named[which]
                        lines.append(f'{named[which]} = {text};')
                        continue
                    text = self._statement(which)
                    for value in (('call', which, False), ('call', which, True)) if what == 'call' else ():
                        if value in uses or value == returned:
                            named[value], kinds[value] = f'v{len(named)}', 'float' if value[2] else 'int'
                            self.names[value], text = named[value], f'{named[value]} = {text}'
                            break
                    lines.append(text)
                if returned is not None:
                    lines.append(f'return {self.write(returned)};')
            finally:
                self.names, self.pointers = keep, through
            locals_ = [f'{kinds[value]} {name};' for value, name in named.items()]
            return [(opening, self.span[1], '\n    '.join(['{', *locals_, *lines]) + '\n}\n')]
        out = []
        self._try(out, write)
        return out

    def ordered(self):
        """[the C `straight` made with the stores of one value moved, or one local assigned elsewhere]. The target's order is the
        scheduler's: a store whose value was ready early stands before those the C has first."""
        if self.theirs.tests:
            return []
        lo, hi = self.span
        stores = [(m.start(), m.end(), m[1]) for m in re.finditer(r'^    (?!v\d+ )(?:\*\([^;\n]*\)|\w[\w.>\[\]-]*) = ([^;\n]*);\n', self.source, re.M) if lo <= m.start() < hi]
        made = [(m.start(), m.end(), None) for m in re.finditer(r'^    v\d+ = [^;\n]*;\n', self.source, re.M) if lo <= m.start() < hi]
        out = []
        for lines in (stores, made):
            for run in _touching(lines):
                groups = []
                for start, end, value in run:
                    if groups and value is not None and groups[-1][1] == value:
                        groups[-1][0] += self.source[start:end]
                    else:
                        groups.append([self.source[start:end], value])
                texts = [text for text, _ in groups]
                moves = sorted(((a, b) for a in range(len(texts)) for b in range(len(texts)) if a != b and b != a - 1),  # (one up is the next one down)
                               key=lambda m: (min(m), abs(m[0] - m[1])))
                for a, b in moves[:MOVES]:
                    order = texts[:a] + texts[a + 1:]
                    order.insert(b, texts[a])
                    if not _before_made(order):
                        out.append(replace(self.source, [(run[0][0], run[-1][1], ''.join(order))]))
        return list(dict.fromkeys(out))

    def frame(self):
        """[the C with an unused array], when its stack frame is that much smaller than the target's."""
        mine, theirs = (next((-_signed(w) for w in words if w >> 16 == 0x27bd), 0) for words in (self.body.words, self.target.words))
        opening = self.code.find('{', self.signature[3][1]) if self.signature else -1
        name = next((n for n in ('pad', 'unused', 'spare') if not re.search(rf'\b{n}\b', self.code)), None)
        if opening < 0 or name is None or not 8 <= theirs - mine <= 0x100:
            return []
        return [replace(self.source, [(opening + 1, opening + 1, f'\n    int {name}[{(theirs - mine) // 4}];')])]

    def parameters(self):
        """The function with one parameter more, at each place it could be, when the target reads more than the C has."""
        if not self.signature:
            return []
        read = set()

        def seen(value):
            if isinstance(value, tuple):
                if value and value[0] == 'param':
                    read.add(value)
                else:
                    for part in value:
                        seen(part)
        for (_, base, _, value) in self.theirs.stores.values():
            if base[0] != 'frame':
                seen(base), seen(value)
        for condition, _ in self.theirs.tests.values():
            seen(condition)
        for j, given in self.passed.items():
            for n in given:
                seen(self.theirs.calls.get(j, {}).get(n))
        named = self.signature[2]
        have = places(named)
        if not read or all(p in have for p in read) or len(named) >= 8:
            return []
        lo, hi = self.signature[3]
        texts = [t for t in self.source[lo:hi].split(',')] if named else []
        if len(texts) != len(named):
            return []
        fresh = next(n for n in (f'arg{len(named)}', 'added', 'extra') if not re.search(rf'\b{n}\b', self.code))
        first = min(p[1] for p in read if p not in have)
        order = sorted(range(len(named) + 1), key=lambda k: (abs(k - first), k))
        return [replace(self.source, [(lo, hi, ', '.join(t.strip() for t in [*texts[:k], f'int {fresh}', *texts[k:]]))]) for k in order[:4]]

    def sources(self, extra=()):
        """Every proposal, the ones that settle the most first. `extra`: edits that drop what only the look-alike does."""
        out = [*self.returned(), *self.frame()]
        changed, (blocks, joined, singles) = [*self.addends(), *self.changed(), *self.through()], self.missing()
        first = [c[-1] for c in changed]
        kept = {self.starts[self.lines[i] - 1] for i in self._stores() if i in self.lines and i in self.ours.stores}
        extra = [e for e in extra if e[0] not in kept]
        # (a member the look-alike sets elsewhere is another store, one more and one fewer: none of the three helps alone)
        for groups in ((first, [b[0] for b in blocks], [lambda: list(extra)]), (first, [b[-1] for b in blocks]), (first, [b[0] for b in blocks]), (first, [s[0] for s in singles], [lambda: list(extra)]),
                       (first, [s[0] for s in singles]), (first, [s[-1] for s in singles]), (first,)):
            self._try(out, lambda groups=groups: self.together(*groups))
        for k, (_, hi, ways) in enumerate(self.near):  # a run parted by an instruction both have (a store moved into a slot)
            beside = [ways, *(w for lo, _, w in self.near[k + 1:k + 3] if lo - hi <= 8)]
            if len(beside) > 1:
                self._try(out, lambda beside=beside: self.together([w[0] for w in beside]))
                self._try(out, lambda beside=beside: self.together([w[-1] for w in beside]))
        calls = [lambda n=n: [(self.starts[n - 1], self.starts[n] - 1, '')] for n in sorted(
            {self.lines[i] for i in self.ours.calls if i not in self.body.pairs and i in self.lines
             and re.fullmatch(rf'\s*{NAME}\s*\([^;{{}}]*\)\s*;\s*', self.text[self.lines[i] - 1])})]
        if calls:  # (a call to something else in its place)
            self._try(out, lambda: self.together(calls, first))
            self._try(out, lambda: self.together(calls, first, [b[0] for b in blocks]))
            self.arrays = True
            self._try(out, lambda: self.together(calls, first, [b[0] for b in blocks]))
            self.arrays = False
        exits, moved, unwanted = self.exits(), self.moved(), [u[0] for u in self.unwanted()]
        if unwanted or moved:
            self._try(out, lambda: self.together(unwanted, [m[0] for m in moved]))
            self._try(out, lambda: self.together(unwanted, [m[0] for m in moved], first, [b[0] for b in blocks]))
        if exits:
            self._try(out, lambda: self.together(first, [b[0] for b in blocks], [e[0] for e in exits]))
            self._try(out, lambda: self.together([e[0] for e in exits]))
            for source in list(dict.fromkeys(out[-2:])):  # (what the ways out share changed, so may what the cases do)
                out += turned(source, self.function)[:2]
        if moved:
            self._try(out, lambda: self.together([m[0] for m in moved], first))
            self._try(out, lambda: self.together([m[-1] for m in moved], first))
        kept = self.kept()
        if kept:
            self._try(out, lambda: self.together([k[0] for k in kept]))
            self._try(out, lambda: self.together([k[0] for k in kept], first))
        for ways in [*kept, *self.placed(), *exits, *changed, *blocks, *joined, *moved, *singles[:8], *self.escapes(), *self.guarded(), *self.swapped(), *self.shifted(), *self.dropped(), *([u] for u in unwanted), *self.leaving_values()]:
            for write in ways:
                self._try(out, write)
        return list(dict.fromkeys(out))[:LIMIT]


def _touching(lines):
    """The lines (start, end, ...) in runs that stand one after the other."""
    runs = []
    for line in lines:
        if runs and runs[-1][-1][1] == line[0]:
            runs[-1].append(line)
        else:
            runs.append([line])
    return [run for run in runs if len(run) > 1]


def _before_made(order):
    """Whether one of the assignments `v1 = ...;` reads a local a later one makes."""
    names = [m and m[1] for m in (re.match(r'\s*(v\d+) =', line) for line in order)]
    return any(name and re.search(rf'\b{name}\b', line.split('=', 1)[1]) for k, line in enumerate(order) for name in names[k:])


def reads(word, register):
    """Whether an instruction reads a general register."""
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    if op == 17:
        return rs in (4, 5, 6) and rt == register
    return rs == register or rt == register and (op in (0, 4, 5, 20, 21) or 40 <= op <= 46)


def _whole(text):
    """Whether one pair of parentheses encloses all of `text`."""
    depth = 0
    for at, char in enumerate(text):
        depth += (char == '(') - (char == ')')
        if depth == 0:
            return at == len(text) - 1
    return False


def _opening(code, closing):
    """The brace the one at `closing` closes, or 0."""
    depth = 0
    for at in range(closing, -1, -1):
        depth += (code[at] == '}') - (code[at] == '{')
        if depth == 0:
            return at
    return 0


def _closing(code, opening):
    depth = 0
    for at in range(opening, len(code)):
        depth += (code[at] == '{') - (code[at] == '}')
        if depth == 0:
            return at + 1
    return -1
