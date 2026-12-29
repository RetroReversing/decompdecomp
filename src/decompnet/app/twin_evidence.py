"""Which C token built which instruction, read from probe compiles of a look-alike's C (app/twin_adapt.py).

A look-alike's C differs from the target's in struct offsets, constants, strings and globals. Aligning its compiled body
with the target says which instruction is wrong, not which token of the C to change: `0x24` may be two structs' field, `1`
is written ten times. So the C is compiled once more with a mark on each token (a struct pushed down by its own amount, a
literal given a number of its own, a string or a repeated global given a name of its own), and the instruction that
changed names its token. Each reader costs one or two compiles, however many tokens it settles, and proposes one source with all of
them changed; the caller judges it like any candidate.

MIPS words are read here (the alignment the drafts use, similar_matches, is MIPS only); project mode and other processors: ROADMAP.
"""
from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .. import elfobj
from ..arch import mips_immediates, mips_values
from ..arch.mips_flow import Flow
from ..forks import csource
from . import lookalike_profiles as literal_text
from . import regional_adapt

STACK = {28, 29, 30}
MEMORY = {32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 46, 49, 53, 55, 57, 61, 63}
LO16, HI16, JUMP, GPREL16 = 6, 5, 4, 7
RAM = 0x80000000, 0x80800000
SHIFTS = (0x400, 0x800, 0x1000, 0x2000)  # one per struct; a sum says a struct inside another
STRINGS = re.compile(r'"(?:\\.|[^"\\\n])*"')
MARKS = 40


@dataclass
class Body:
    """One compile of a candidate: its words, what its relocated fields name, and how it lines up with the target."""
    source: str
    words: list
    refs: dict                       # instruction index -> (relocation type, symbol, addend)
    obj: bytes = b''
    score: int = 0
    exact: bool = False
    rows: list = field(default_factory=list)
    pairs: dict = field(default_factory=dict)  # instruction index -> the target's
    plain: dict | None = None  # the pairs by instruction alone, where `pairs` lined the stores up again
    flow: object = None  # what it computes (arch/mips_flow.py), for a body that was judged


def words(code: bytes, big: bool) -> list[int]:
    order = 'big' if big else 'little'
    return [int.from_bytes(code[i:i + 4], order) for i in range(0, len(code) - 3, 4)]


def unrecorded(words_, refs, own) -> dict[int, tuple]:
    """{instruction: (relocation type, address, 0)} for the addresses the target forms with no relocation recorded, as a function
    just split off has it: `lui $v0, 0x8008; lh $v0, -0x15AC($v0)` is a global like any other."""
    flow, out, last = Flow(words_, refs, own), {}, {}
    for i, word in enumerate(words_):
        op, rs = word >> 26, word >> 21 & 31
        if op == 15 and i not in refs:
            last[word >> 16 & 31, word & 0xffff] = i
        held = (flow.before[i] or i and flow.before[i - 1] or {}).get(rs)  # (a jump's slot has the state the jump had)
        if i in refs or op != 9 and op not in MEMORY or not held or held[0] != 'int' or held[1] & 0xffff or (rs, held[1] >> 16) not in last:
            continue
        address = held[1] + _low(word)
        if RAM[0] <= held[1] and address < RAM[1]:
            out[last[rs, held[1] >> 16]], out[i] = (HI16, address, 0), (LO16, address, 0)
    return out


def _low(word):
    value = word & 0xffff
    return value - 0x10000 if value & 0x8000 else value


def _kind(word):
    """What an instruction does without its registers and numbers: two bodies are lined up by it."""
    op = word >> 26
    return (op, word & 63) if op == 0 else (op, word >> 21 & 31, word & 63) if op == 17 else (op,)


def aligned(ours: list[int], theirs: list[int]) -> dict[int, int]:
    """{our instruction: theirs} for the instructions of the same kind in order."""
    a, b = [_kind(w) for w in ours], [_kind(w) for w in theirs]
    if a == b:
        return {i: i for i in range(len(a))}
    return {i + k: j + k for i, j, n in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() for k in range(n)}


def rebuilt(ours: list[int], theirs: list[int], band=60) -> dict[int, int]:
    """aligned() for two builds of one source, which keep their order: the most instructions in order. Of a loop the function has twice
    `aligned` can take the second for the first, the longest run being there, and leaves the rest of both without a partner."""
    pairs = aligned(ours, theirs)
    if not ours or not theirs or len(pairs) >= .9 * min(len(ours), len(theirs)):
        return pairs
    a, b, slope = [_kind(w) for w in ours], [_kind(w) for w in theirs], len(theirs) / len(ours)
    best, came = {-1: 0}, []  # (the last row's score for each place of the other build, near the diagonal; how each was reached)
    for i, word in enumerate(ours):
        row, steps = {}, {}
        low, high = max(0, int(i * slope) - band), min(len(theirs), int(i * slope) + band)
        for j in range(low - 1, high):
            up, left = best.get(j, -1), row.get(j - 1, -1)
            both = best.get(j - 1, 0 if j == 0 or i == 0 else -1) + (3 if word == theirs[j] else 2) if j >= 0 and a[i] == b[j] else -1
            row[j] = max(up, left, both, 0)
            steps[j] = 'both' if both == row[j] else 'up' if up == row[j] else 'left'
        best = row
        came.append(steps)
    i, j, out = len(ours) - 1, max(best, key=lambda k: (best[k], -k)), {}
    while i >= 0 and j >= 0 and j in came[i]:
        step = came[i][j]
        if step == 'both':
            out[i], i, j = j, i - 1, j - 1
        elif step == 'up':
            i -= 1
        else:
            j -= 1
    return dict(sorted(out.items())) if len(out) > len(pairs) else pairs


LOADS, STORES = {32, 33, 34, 35, 36, 37, 38, 49, 53, 55}, {40, 41, 42, 43, 46, 57, 61, 63}


def _alike(a, b):
    """The same kind, or two loads or stores of the same register file and base at another width."""
    if _kind(a) == _kind(b):
        return True
    x, y = a >> 26, b >> 26
    return (a >> 21 & 31) == (b >> 21 & 31) and any({x, y} <= kinds and (x >= 48) == (y >= 48) for kinds in (LOADS, STORES))


def row_pairs(rows, ours: list[int], theirs: list[int]) -> dict[int, int]:
    """aligned(), as the judge's diff lined the two bodies up; its own alignment when the rows don't count them all."""
    out, i, j = {}, 0, 0
    for _, target, own in rows:
        if target and own and i < len(ours) and j < len(theirs) and _alike(ours[i], theirs[j]):
            out[i] = j
        i, j = i + bool(own), j + bool(target)
    return out if (i, j) == (len(ours), len(theirs)) else aligned(ours, theirs)


def values(code: list[int], relocated: set[int]) -> dict[int, int]:
    """{instruction: the constant it builds or uses}: an LUI with the ORI/ADDIU that completes it as one 32-bit value (at
    both), other immediates signed as the processor reads them. Not addresses, branches or stack slots."""
    out = {}
    for i, word in enumerate(code):
        op = word >> 26
        if i in relocated or i in out:
            continue
        if op == 15:
            register, value = word >> 16 & 31, (word & 0xffff) << 16
            for j in range(i + 1, min(i + 5, len(code))):
                later = code[j]
                if later >> 26 in (13, 9) and j not in relocated and later >> 21 & 31 == register == later >> 16 & 31:
                    value = value | later & 0xffff if later >> 26 == 13 else value + _low(later) & 0xffffffff
                    out[j] = value
                    break
                if later >> 16 & 31 == register and later >> 26 not in (4, 5, 6, 7, 17):
                    break
            out[i] = value
        elif op in mips_immediates.IMMEDIATE_OPS or op in MEMORY:
            if word >> 21 & 31 in STACK:
                continue
            out[i] = word & 0xffff if op in mips_immediates.UNSIGNED_OPS else _low(word)
    return out


def before(source, function, text):
    """The source with declarations put just before the function's definition, after the types they may use."""
    span = csource.find(source, function)
    at = span[0] if span else 0
    return source[:at] + ('' if not at or source[at - 1] == '\n' else '\n') + text + source[at:]


def undescribed(source, function):
    """The source without the comments right above the function: they describe the look-alike, not what is made of its C."""
    span = csource.find(source, function)
    if not span:
        return source
    start = span[0] + len(source[span[0]:]) - len(re.sub(r'\A(?:\s*/\*.*?\*/)+\s*', '', source[span[0]:], flags=re.S))
    return re.sub(r'(?:^[ \t]*/\*(?:(?!\*/).)*\*/\s*)+\Z', '', source[:start], flags=re.S | re.M) + source[start:]


def replace(source, edits):
    for start, end, text in sorted(set(edits), reverse=True):
        source = source[:start] + text + source[end:]
    return source


# ------------------------------------------------------------------ strings

def strings(body: Body, target, compile_, read_text, name_at):
    """The C with each string literal the one the target's aligned instruction loads (its global when that is no text)."""
    code = re.sub(r'/\*.*?\*/|//[^\n]*|^[ \t]*#[^\n]*', lambda m: re.sub(r'[^\n]', ' ', m[0]), body.source, flags=re.S | re.M)
    found = list(STRINGS.finditer(code))[:MARKS]
    if not found:
        return None
    marks = ''.join(f'extern char twin_mark_s{k}[];\n' for k in range(len(found)))
    probe = compile_(marks + replace(body.source, [(m.start(), m.end(), f'twin_mark_s{k}') for k, m in enumerate(found)]))
    if probe is None:
        return None
    pairs, wanted = aligned(probe.words, target.words), {}
    for i, (kind, symbol, _) in probe.refs.items():
        mark = re.fullmatch(r'twin_mark_s(\d+)', symbol)
        if kind == LO16 and mark and pairs.get(i) in target.refs:
            wanted.setdefault(int(mark[1]), set()).add(target.refs[pairs[i]][1])
    edits, declared = [], set()
    for k, addresses in wanted.items():
        if len(addresses) != 1:
            continue
        address = next(iter(addresses))
        text = read_text(address)
        if text is None:
            text = name_at(address)
            declared.add(text)
        if text != found[k][0]:
            edits.append((found[k].start(), found[k].end(), text))
    if not edits:
        return None
    known = set(re.findall(r'\w+', body.source))
    return ''.join(f'extern char {n}[];\n' for n in sorted(declared - known)) + replace(body.source, edits)


# ------------------------------------------------------------------ globals and callees

def _declaration(name, source, header):
    pattern = re.compile(rf'^[^\n;{{}}]*\b{re.escape(name)}\b[^\n;{{}}]*;[ \t]*$', re.M)
    for text in (source, header):
        for m in pattern.finditer(text):
            line = m[0].strip()
            if re.match(r'(?:extern\b|(?:[A-Za-z_]\w*[ \t*]+)+' + re.escape(name) + r'[ \t]*\()', line) and not line.startswith(('return', '#', 'typedef')) \
                    and (text is header or m[0][:1] not in ' \t'):
                return line
    return None


def symbols(body: Body, target, compile_, address_of, name_at, header, function):
    """The C with each global and callee the one the target's aligned instruction names. A name every aligned use agrees on is renamed; one whose
    uses go to different addresses gets a name per use for a probe, which tells them apart."""
    votes = defaultdict(Counter)
    for i, (kind, symbol, addend) in body.refs.items():
        if kind not in (LO16, JUMP) or not re.fullmatch(r'[A-Za-z_]\w*', symbol) or symbol == function:
            continue
        there = target.refs.get(body.pairs.get(i))
        here = address_of(symbol)
        if there is None or there[0] != kind or here is None:
            continue
        votes[symbol][there[1] - (addend if kind == LO16 else 0), kind] += 1
    names, split = {}, []
    for symbol, counts in votes.items():
        if all(address == address_of(symbol) for address, _ in counts):
            continue
        if len(counts) == 1:
            (address, kind), = counts
            names[symbol] = name_at(address, kind == JUMP)
        else:
            split.append(symbol)
    edits, declared, known = [], {}, set(re.findall(r'\w+', body.source + header))
    first = body.source.find('{', max(body.source.find(f'{function}('), 0))
    uses = []
    if split:
        code = regional_adapt._code_only(body.source)
        marks, lines = [], []
        for symbol in split:
            line = _declaration(symbol, body.source, header)
            for m in re.finditer(rf'(?<![\w.>]){re.escape(symbol)}\b', code):
                if line and m.start() > first and len(uses) < MARKS:
                    mark = f'twin_mark_g{len(uses)}'
                    uses.append((m, symbol, line))
                    marks.append((m.start(), m.end(), mark))
                    lines.append(re.sub(rf'\b{re.escape(symbol)}\b', mark, line))
        probe = compile_(before(replace(body.source, marks), function, '\n'.join(lines) + '\n')) if uses else None
        if probe is not None:
            pairs, wanted = aligned(probe.words, target.words), defaultdict(Counter)
            for i, (kind, symbol, addend) in probe.refs.items():
                mark = re.fullmatch(r'twin_mark_g(\d+)', symbol)
                there = target.refs.get(pairs.get(i))
                if mark and kind in (LO16, JUMP) and there is not None and there[0] == kind:
                    wanted[int(mark[1])][there[1] - (addend if kind == LO16 else 0), kind] += 1
            for k, counts in wanted.items():
                (address, kind), _ = counts.most_common(1)[0]
                m, symbol, line = uses[k]
                new = name_at(address, kind == JUMP)
                if new != symbol:
                    edits.append((m.start(), m.end(), new))
                    if new not in known:
                        declared.setdefault(new, re.sub(rf'\b{re.escape(symbol)}\b', new, line))
    return names, edits, declared


# ------------------------------------------------------------------ struct layouts

def _spans(pushes):
    """{sum of shifts: the structs in it}"""
    out = {}
    for bits in range(1, 1 << len(pushes)):
        out[sum(s for k, s in enumerate(pushes) if bits >> k & 1)] = [k for k in range(len(pushes)) if bits >> k & 1]
    return out


def field_votes(body: Body, target, compile_, items, layouts):
    """{(struct, member): Counter(how far the target's aligned access is from ours)}: a probe with each struct's fields pushed
    down by an amount of its own says which struct each load, store and field address goes through."""
    source = body.source
    for k in reversed(range(len(items))):
        at = source.index('{', items[k].match.start()) + 1
        source = source[:at] + f' char twin_push{k}[{SHIFTS[k]:#x}];' + source[at:]
    probe = compile_(source)
    if probe is None:
        return {}
    known, votes = _spans(SHIFTS[:len(items)]), defaultdict(Counter)
    for i, j in aligned(body.words, probe.words).items():
        ours, pushed = body.words[i], probe.words[j]
        if (ours >> 26 not in MEMORY and ours >> 26 != 9) or i in body.refs or ours >> 21 & 31 in STACK | {0}:
            continue
        through = known.get(_low(pushed) - _low(ours))
        if through is None or i not in body.pairs:
            continue
        theirs = target.words[body.pairs[i]]
        if body.pairs[i] in target.refs or theirs >> 21 & 31 in STACK | {0}:
            continue
        # a struct inside another moves with the one around it
        outer = next((k for k in through if not any(re.search(rf'\b{re.escape(items[k].type)}\b', items[o].body)
                                                    for o in through if o != k)), through[0])
        at = _low(ours)
        fields = layouts[outer][0]
        member = next((n for n, (offset, size) in enumerate(fields) if offset <= at < offset + max(size, 1)), None)
        if member is not None:
            votes[outer, member][_low(theirs) - at] += 1
    return votes


def named_members(body: Body, target, lines, measure_structs):
    """The C with a member moved by what the instructions of a line that names it are off by. For a loop whose pointer the compiler set past the
    start of its record: a push moves the pointer and the offset alike, so field_votes can't see through it."""
    items = [s for s in regional_adapt.structs(body.source)][:len(SHIFTS)]
    text, votes = regional_adapt._code_only(body.source).split('\n'), defaultdict(Counter)
    where = {name: (k, n) for k, item in enumerate(items) for n, (_, name) in enumerate(item.members)}
    for i, j in body.pairs.items():
        ours, theirs = body.words[i], target.words[j]
        if ours >> 26 not in MEMORY or i in body.refs or j in target.refs or ours >> 21 & 31 in STACK or not 1 <= lines.get(i, 0) <= len(text):
            continue
        named = {where[m] for m in re.findall(r'(?:->|\.)\s*(\w+)', text[lines[i] - 1]) if m in where}
        delta = _low(theirs) - _low(ours)
        for member in named if not delta else named if len(named) == 1 else ():  # (a line with no difference holds all its members in place)
            votes[member][delta] += 1
    if not any(delta for counts in votes.values() for delta in counts):
        return None
    sizes = measure_structs(body.source, items)
    return _moved(body.source, items, sizes, votes) if sizes else None


def _shrunk(decl, width):
    """A byte array's declaration at another length, or None for any other member."""
    m = re.fullmatch(r'((?:unsigned |signed )?char|u8|s8)\s+(\w+)\s*\[[^\]]*\]', decl.strip())
    return f'{m[1]} {m[2]}[0x{width:X}]' if m and width > 0 else None


def laid_out(item, layout, votes, used):
    """The struct's definition with each member where the target reads it: the best attested first, one that would overlap a better
    attested one left out of its vote. Members nothing reads give way; members only the C names keep their place in the order."""
    fields, size = layout
    placed, taken = {}, []

    def free(at, width):
        return at >= 0 and all(at + width <= lo or at >= hi for lo, hi in taken)

    order = sorted((n for n in range(len(fields)) if votes.get(n)), key=lambda n: -max(votes[n].values()))
    for n in order:
        offset, width = fields[n]
        for delta, _ in votes[n].most_common():
            array = _shrunk(item.members[n][0], width)
            room = min([lo for lo, _ in taken if lo > offset + delta] + [offset + delta + width]) - (offset + delta) if array else width
            if free(offset + delta, room) and room > 0 and ((offset + delta) % min(width, 4) == 0 if width in (2, 4, 8) else True):
                placed[n] = (offset + delta, room)
                taken.append((offset + delta, offset + delta + room))
                break
    if all(at == fields[n][0] for n, (at, _) in placed.items()):
        return None
    moved = [(fields[n][0], placed[n][0] - fields[n][0]) for n in sorted(placed)]
    for n, (offset, width) in enumerate(fields):
        if n in placed or item.members[n][1] not in used:
            continue
        near = min(moved, key=lambda m: abs(m[0] - offset))[1]
        spot = next((at for at in (offset + near, offset) if free(at, width)), None)
        if spot is None:
            return None
        placed[n] = (spot, width)
        taken.append((spot, spot + width))
    rows = sorted((at, width, n) for n, (at, width) in placed.items())
    end = rows[-1][0] + rows[-1][1]
    out = []
    for at, width, n in rows:
        decl, name = item.members[n]
        out.append((_shrunk(decl, width) or decl if width != fields[n][1] else decl, name, at, width))
    return regional_adapt.relaid(item, out, max(size, end))


def layouts(body: Body, target, compile_, measure_structs):
    """The C with the structs it defines laid out as the target reads them, or None."""
    items = [s for s in regional_adapt.structs(body.source)][:len(SHIFTS)]
    if not items:
        return None
    sizes = measure_structs(body.source, items)
    if sizes is None:
        return None
    return _moved(body.source, items, sizes, field_votes(body, target, compile_, items, sizes))


def _moved(source, items, sizes, votes):
    """The source with its structs laid out by their members' votes, or None when none moves."""
    out = source
    for k in reversed(range(len(items))):
        mine = {n: c for (s, n), c in votes.items() if s == k}
        if not any(delta for c in mine.values() for delta in c):
            continue
        rest = source[:items[k].match.start()] + source[items[k].match.end():]
        text = laid_out(items[k], sizes[k], mine, set(re.findall(r'(?:->|\.)\s*(\w+)', rest)))
        if text:
            out = out[:items[k].match.start()] + text + out[items[k].match.end():]
    return out if out != source else None


# ------------------------------------------------------------------ numbers

def _mark(value, k):
    """A number of its own, built the way `value` is (one instruction or two, small or not)."""
    size = abs(value)
    if size < 120 and size:
        return 11 + 7 * k if 11 + 7 * k < 0x7f else 0x200 + 0x2f * k
    if size < 0x8000:  # (offsets of zero too)
        return 0x2003 + 0x53 * k
    if size < 0x10000:
        return 0x9003 + 0x53 * k
    high = 0x1203 + 0x25 * k
    return high << 16 if not size & 0xffff else high << 16 | 0x1235 + k


def _float_mark(bits, k):
    return 0x42A10000 + (k << 17) if not bits & 0xffff else 0x42A11235 + (k << 17) + k


def _skipped(source):
    """Spans whose numbers build no instruction of their own: struct bodies and array dimensions."""
    spans = [m.span() for m in regional_adapt.STRUCT.finditer(source)]
    spans += [m.span() for m in re.finditer(r'^[ \t]*(?:extern[ \t]+)?(?:[A-Za-z_]\w*[ \t]+)+\**\w+[ \t]*(?:\[[^\]\n]*\])+[ \t]*(?=[;=])', source, re.M)]
    return spans


def _same_use(ours: int, theirs: int) -> bool:
    """Whether the number of the target's instruction is evidence for ours: the same kind of access or operation, both
    building from nothing or both adding to a register, and a number built from nothing for the same argument. An
    alignment paired `addiu $a1, $v0, 0x104` with the `li $a0, 0x233` of another call, and an offset took the value."""
    a, b = ours >> 26, theirs >> 26
    if a in MEMORY or b in MEMORY:
        return a in MEMORY and b in MEMORY
    if a != b:
        return False
    if a not in (9, 13):
        return True
    from_nothing = ours >> 21 & 31 == 0, theirs >> 21 & 31 == 0
    if from_nothing[0] != from_nothing[1]:
        return False
    into = ours >> 16 & 31, theirs >> 16 & 31
    return not from_nothing[0] or into[0] == into[1] or not any(4 <= r < 8 for r in into)


def numbers(body: Body, target, compile_, shared=False):
    """The C with each literal the number the target's aligned instruction has. Only literals whose value the bodies disagree on somewhere are
    marked; one instruction off by a fixed step from its literal (`x > 20` is `slti 21`, an index is scaled) keeps the step. `shared`: a float the C writes twice stays one number, as GCC keeps
    it in one register: told apart, the two are other code. None when no float is written twice."""
    ours, theirs = values(body.words, set(body.refs)), values(target.words, set(target.refs))
    mask = literal_text.MASK
    wrong = {ours[i] & mask for i, j in body.pairs.items() if i in ours and j in theirs and ours[i] & mask != theirs[j] & mask}
    if not wrong:
        return None
    near = {(w * scale + step) & mask for w in wrong for step in (0, 1, -1) for scale in (1,)}
    near |= {w // s for w in wrong for s in (2, 4, 8) if w % s == 0 and w < 0x8000}
    near |= {-w & mask for w in wrong}  # (`p - 0x554` builds -0x554)
    skip = _skipped(body.source)
    chosen, edits, marks, repeated = [], [], {}, False
    for literal in literal_text.literals(body.source):
        if literal[5] == 0 and not re.search(r',[^,()]*\*+\s*,\s*$|\+\s*$', body.source[max(0, literal[0] - 80):literal[0]]):
            continue  # (a zero builds no number, but an offset of zero builds an access: `M2C_FIELD(p, s32 *, 0)`)
        if literal[5] > 1 and literal[5] & literal[5] - 1 == 0 and re.search(r'[*/%]\s*$|<<\s*$|>>\s*$', body.source[max(0, literal[0] - 8):literal[0]]):
            continue  # (a scale builds a shift, and its mark a chain of them: Statements.shifts reads it)
        subscript = body.source[:literal[0]].rstrip().endswith('[')  # (`tc[1]` is off by the element's size, not by 1)
        if literal[5] & mask not in near and not subscript or any(lo <= literal[0] < hi for lo, hi in skip) or len(chosen) >= MARKS:
            continue
        mark = _mark(literal[5], len(chosen))
        text = literal_text._written(literal, -mark & mask if literal[5] < 0 else mark)
        if text is not None:
            chosen.append(('int', literal, -mark if literal[5] < 0 else mark))
            edits.append((literal[0], literal[1], text))
    for token in literal_text.FLOAT.finditer(body.source):
        if not token[1]:
            continue
        minus = literal_text._unary_minus(body.source, token.start())
        bits = literal_text._bits(float(token[1]) * (1 if minus is None else -1))
        if bits is None or bits & 0x7fffffff == 0 or bits not in wrong or len(chosen) >= MARKS:
            continue
        mark = _float_mark(bits, marks.setdefault(bits, len(chosen)) if shared else len(chosen))
        repeated |= marks.get(bits, len(chosen)) != len(chosen)
        start = token.start() if minus is None else minus
        chosen.append(('float', (start, token.end(), token[2]), mark))
        edits.append((start, token.end(), literal_text._float_text(mark, token[2])))
    if not chosen or shared and not repeated:
        return None
    probe = compile_(replace(body.source, edits))
    if probe is None:
        return None
    marked, back = values(probe.words, set(probe.refs)), {j: i for i, j in aligned(body.words, probe.words).items()}
    straight = aligned(probe.words, target.words)
    wanted = defaultdict(Counter)
    for j, value in marked.items():
        i = back.get(j)
        there = body.pairs.get(i) if i is not None else straight.get(j)
        if there is None or there not in theirs or (i is not None and ours.get(i) == value):
            continue
        if not _same_use(probe.words[j], target.words[there]):
            continue
        goal = theirs[there]
        for k, (kind, literal, mark) in enumerate(chosen):
            if kind == 'float':
                if value & mask == mark:
                    wanted[k][goal & mask] += 1
                continue
            for scale in (1, -1, 2, 4, 8):
                step = value - mark * scale
                # (an element after a member's offset: our own number says the same step, `8 + 1 * 2`)
                placed = scale in (2, 4, 8) and i in ours and step == ours[i] - literal[5] * scale
                if (abs(step) <= (1 if scale in (1, -1) else 0) or placed) and (goal - step) % scale == 0:
                    wanted[k][(goal - step) // scale] += 1
                    break
    edits = []
    for k, counts in wanted.items():
        kind, literal, _ = chosen[k]
        goal = counts.most_common(1)[0][0]
        if kind == 'float':
            text = literal_text._float_text(goal, literal[2])
            if text is not None and text.startswith('-') and body.source[:literal[0]].endswith('-'):
                text = ' ' + text
        else:
            # `p - 0x554` where the target adds 0x88: the operator turns (its number alone can't say a change of sign)
            signed = goal - (1 << 32) if goal > 0x7fffffff else goal
            turned = (signed < 0) != literal[4] and re.compile(r'(?<=[\w)\]])\s*([-+])\s*$').search(body.source, max(0, literal[0] - 80), literal[0])
            if turned and turned[1] == ('-' if literal[4] else '+'):
                text = literal_text._written((*literal[:4], False, abs(literal[5])), abs(signed))
                edits.append((turned.start(1), turned.end(1), '+' if literal[4] else '-'))
            else:
                text = literal_text._written(literal, goal & mask if goal < 0 else goal) if goal != literal[5] else None
        if text is not None and text != body.source[literal[0]:literal[1]]:
            edits.append((literal[0], literal[1], text))
    return replace(body.source, edits) if edits else None


NUMBER = re.compile(r'(?<![\w.])((?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+)([fF]?)(?![\w.])')


def pooled(body: Body, target, flow, read, function, big=True):
    """The C with each number the compiler keeps in memory (every double, and SN's floats) the one the target reads there, in the
    target's precision: a library routine's `1.99996` is `1.99996f` in the game that has a float there."""
    votes = defaultdict(Counter)
    for i, data in elfobj.literal_pool(body.obj, function).items():
        j = body.pairs.get(i)
        if j not in flow.loads or body.words[i] >> 26 not in (49, 53) or target.words[j] >> 26 not in (49, 53):
            continue
        base, offset = flow.loads[j][1:3]
        address = base[1] + base[2] + offset if base[0] == 'address' and isinstance(base[1], int) else base[1] + offset if base[0] == 'int' else None
        old, new = (4 if w >> 26 == 49 else 8 for w in (body.words[i], target.words[j]))
        there = bytes(read(address, new) or b'') if address else b''
        if len(there) == new:
            votes[_number(data[:old], big), old][_number(there, big), new] += 1
    span, edits = csource.find(body.source, function), []
    for (value, width), counts in votes.items():
        goal = counts.most_common(1)[0][0]
        if len(counts) != 1 or goal == (value, width) or not goal[0] == goal[0] or abs(goal[0]) == float('inf'):
            continue
        for m in NUMBER.finditer(regional_adapt._code_only(body.source), *(span or ())):
            minus = literal_text._unary_minus(body.source, m.start())
            written = float(m[1]) if width == 8 else _number(struct.pack('>f', float(m[1])), True)
            if bool(m[2]) != (width == 4) or (written if minus is None else -written) != value:
                continue
            text = repr(goal[0]) if goal[1] == 8 else literal_text._float_text(int.from_bytes(struct.pack('>f', goal[0]), 'big'), 'f')
            start = m.start() if minus is None else minus
            edits.append((start, m.end(), ' ' + text if text.startswith('-') and body.source[:start].endswith('-') else text))
    return replace(body.source, edits) if edits else None


def _number(data, big):
    return struct.unpack(('>' if big else '<') + ('f' if len(data) == 4 else 'd'), data)[0]


# ------------------------------------------------------------------ statements: values stored and passed, lines the target lacks

def one_per_line(source, function):
    """The source with each statement of the function on a line of its own: the compiler's line table then names statements."""
    span = csource.find(source, function)
    if not span:
        return source
    code = regional_adapt._code_only(source)
    out, last, depth = [], span[0], 0
    begin = code.find('{', span[0])
    if begin < 0:
        return source
    for at in range(begin, span[1]):
        char = code[at]
        depth += (char == '(') - (char == ')')
        if char in ';{}' and depth == 0:
            rest = code[at + 1:span[1]]
            follows = rest.lstrip(' \t')
            if follows and follows[0] not in '\n;,)' and not re.match(r'\s*while\b', rest):
                out.append(source[last:at + 1] + '\n')
                last = at + 1
    made = source[:span[0]] + ''.join(out) + source[last:]
    return made if not re.search(r'\\\n', source[span[0]:span[1]]) else source  # (a macro's continued lines stay)


def _text(value, kind=None):
    if kind == 'float':
        return literal_text._float_text(value, 'f')
    signed = value - (1 << 32) if value >= 0xffff0000 else value
    return str(signed) if abs(signed) < 256 else f'0x{signed:X}'


def _arguments(code, opening):
    """[(start, end)] of a call's arguments, `opening` at its parenthesis, or None when it doesn't close."""
    depth, starts, out = 0, opening + 1, []
    for at in range(opening, len(code)):
        char = code[at]
        depth += (char in '([{') - (char in ')]}')
        if depth == 0:
            if code[starts:at].strip():
                out.append((starts, at))
            return out
        if char == ',' and depth == 1:
            out.append((starts, at))
            starts = at + 1
    return None


class Statements:
    """The C lines of a body's instructions, and what the target stores, passes and calls where they line up."""

    def __init__(self, body: Body, target, lines: dict[int, int], name_at):
        self.body, self.target, self.lines, self.name_at = body, target, lines, name_at
        self.text = body.source.split('\n')
        self.code = regional_adapt._code_only(body.source)
        self.starts = [0]
        for line in self.text:
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.stores, self.calls = mips_values.read(body.words, body.refs)
        self.their_stores, self.their_calls = mips_values.read(target.words, target.refs)

    def _call(self, i):
        """[(start, end)] of the arguments of the call instruction `i` makes, found on or just around its line."""
        ref, line = self.body.refs.get(i), self.lines.get(i)
        if ref is None or line is None:
            return None
        for near in (line, line - 1, line - 2, line + 1):
            if not 1 <= near <= len(self.text):
                continue
            lo, hi = self.starts[near - 1], self.starts[near]
            found = list(re.finditer(rf'\b{re.escape(ref[1])}\s*\(', self.code[lo:hi]))
            if len(found) == 1:
                return _arguments(self.code, lo + found[0].end() - 1)
        return None

    def _spelled(self, value):
        if value is None:
            return None
        if value[0] == 'int':
            return _text(value[1])
        if value[0] == 'address':
            return '&' + self.name_at(value[1]) if value[2] == 0 else None
        return None

    def values(self):
        """[edit]: the right side of a store and the argument of a call that the target makes a constant where this C doesn't, or another one."""
        edits = []
        for i, (size, ours, _, _, _) in self.stores.items():
            theirs = self.their_stores.get(self.body.pairs.get(i))
            if theirs is None or not self._same_place(self.stores[i], theirs) or theirs[0] != size or theirs[1] is None or theirs[1][0] != 'int' or theirs[1] == ours or i not in self.lines:
                continue
            if ours is not None and ours[0] == 'int' and size < 4 and (ours[1] ^ theirs[1][1]) & (1 << 8 * size) - 1 == 0:
                continue
            line = self.lines[i]
            lo, hi = self.starts[line - 1], self.starts[line] - 1
            m = re.match(r'(\s*[^=;{}]*[^=!<>+\-*/&|^%\s]\s*=)(?!=)\s*([^;]*?)\s*;\s*$', self.code[lo:hi])
            if m and '=' not in re.sub(r'[=!<>]=', '', m[2]):
                kind = 'float' if self.body.words[i] >> 26 == 57 else None
                text = _text(theirs[1][1], kind)
                if text:
                    edits.append((lo + m.start(2), lo + m.end(2), text))
        for i, ours in self.calls.items():
            j = self.body.pairs.get(i)
            theirs = self.their_calls.get(j)
            if theirs is None or not self._same_callee(i, j):
                continue
            spans = self._call(i)
            for n, value in theirs.items():
                if value is None or value[0] != 'int' or value == ours.get(n) or spans is None or n >= len(spans):
                    continue
                lo, hi = spans[n]
                lead = len(self.code[lo:hi]) - len(self.code[lo:hi].lstrip())
                edits.append((lo + lead, hi, _text(value[1])))
        return [e for e in dict.fromkeys(edits) if self.body.source[e[0]:e[1]] != e[2]]

    def _same_place(self, ours, theirs):
        """Whether two stores write the same member or global. The alignment pairs instructions by their shape, so an inserted `sh $zero,
        0xC($a2)` was lined up with the target's `sh $v0, 0x8($a2)` and given its 78."""
        (_, _, _, offset, ref), (_, _, _, their_offset, their_ref) = ours, theirs
        if ref is None or their_ref is None:
            return ref is None and their_ref is None and offset == their_offset
        kind, symbol, addend = ref
        return their_ref[0] == kind and self.name_at(their_ref[1] - addend) == symbol

    def _same_callee(self, i, j):
        ours, theirs = self.body.refs.get(i), self.target.refs.get(j)
        if ours is None or theirs is None:
            return ours is None and theirs is None
        return self.name_at(theirs[1], True) == ours[1]

    def shifts(self):
        """[edit]: the scale or shift count on the line of a constant shift the target makes by another amount."""
        edits = []
        for i, j in self.body.pairs.items():
            ours, theirs = self.body.words[i], self.target.words[j]
            old, new = ours >> 6 & 31, theirs >> 6 & 31
            # (By 31 is a sign taken, the compiler's own beside a division's shift: lined up with the quotient's `>> 1`, it cut `x >> 0x1F` to `x >> 0x1`.)
            if ours >> 26 or theirs >> 26 or ours & 63 not in (0, 2, 3) or ours & 63 != theirs & 63 or old == new or 31 in (old, new) or i not in self.lines:
                continue
            lo, hi = self.starts[self.lines[i] - 1], self.starts[self.lines[i]] - 1
            for literal in literal_text.literals(self.body.source):
                if lo <= literal[0] < hi:
                    for value, to in ((1 << old, 1 << new), (old, new)):
                        if literal[5] == value and (text := literal_text._written(literal, to)) is not None:
                            edits.append((literal[0], literal[1], text))
                            break
        return list(dict.fromkeys(edits))

    def extra(self):
        """[edit]: statements none of whose instructions the target has, a whole `if` or loop first."""
        have, lack = defaultdict(int), defaultdict(int)
        for i, line in self.lines.items():
            (have if i in self.body.pairs else lack)[line] += 1
        out = []
        for line in sorted(lack):
            text = self.code[self.starts[line - 1]:self.starts[line] - 1]
            if have[line] > lack[line]:
                continue
            if re.search(r'\{\s*$', text) and re.match(r'\s*(?:if|while|for)\b', text):
                end = _closed(self.code, self.starts[line - 1] + text.rindex('{'))
                last = self.code.count('\n', 0, end) + 1
                inside = range(line, last + 1)
                if end > 0 and sum(have[n] for n in inside) <= sum(lack[n] for n in inside) // 3 \
                        and not re.match(r'\s*else\b', self.code[end:]):
                    out.append((self.starts[line - 1], end, ''))
            elif re.search(r';\s*$', text) and not re.search(r'[{}]|\b(?:return|goto|break|continue|case|default|while|for)\b', text) \
                    and text.count('(') == text.count(')') and have[line] <= lack[line]:
                bare = re.match(r'\s*(?:if\s*\(.*\)|else)\s*$', self.code[self.starts[max(line - 2, 0)]:self.starts[line - 1] - 1]) if line > 1 else None
                out.append((self.starts[line - 1], self.starts[line] - 1, ';' if bare else ''))
        return out

    def missing(self):
        """[edit]: a constant store or a call only the target makes, written before the line of the next instruction both have."""
        back = {j: i for i, j in self.body.pairs.items()}
        exprs = self._registers(back)
        out = []

        def places(j):
            after = next((self.lines[back[k]] for k in range(j + 1, len(self.target.words)) if back.get(k) in self.lines), None)
            before_ = next((self.lines[back[k]] + 1 for k in range(j - 1, -1, -1) if back.get(k) in self.lines), None)
            return [n for n in dict.fromkeys((before_, after)) if n and n <= len(self.text) and _runs_here(self.code[:self.starts[n - 1]])]

        for j, (size, value, base, offset, ref) in self.their_stores.items():
            if j in back or value is None or value[0] != 'int' or base == 29:
                continue
            kind = {1: 's8', 2: 's16', 4: 'f32' if self.target.words[j] >> 26 == 57 else 's32'}[size]
            held = self._held(exprs, base, j)
            if ref is not None:
                where = f'*({kind} *) &{self.name_at(ref[1])}'
            elif held is not None:
                where = f'*({kind} *) ((u8 *) {held} + {offset:#x})'
            else:
                continue
            text = f"{where} = {_text(value[1], 'float' if kind == 'f32' else None)};"
            out += [(self.starts[n - 1], self.starts[n - 1], text + '\n') for n in places(j)]
        for j, arguments in self.their_calls.items():
            if j in back or j not in self.target.refs:
                continue
            callee, written = self.name_at(self.target.refs[j][1], True), []
            for n in range(max(arguments, default=-1) + 1):
                value = arguments.get(n)
                written.append(self._spelled(value) or (self._held(exprs, value[1], j) if value and value[0] == 'copy' else None))
            if None in written:
                written = None
            for n in places(j):
                for args in ([written] if written is not None else []) + ([[]] if written else []):
                    out.append((self.starts[n - 1], self.starts[n - 1], f"{callee}({', '.join(args)});\n"))
        return out

    def switched(self):
        """[[edit, edit]]: a call on the line before a `switch` written as what it switches on. m2c's twin stored the result in
        a field after the switch, so the fit's donor switches on the field and the call stands before it, its result lost.
        Only for a callee whose result the target tests straight after the call: the rewrite switches on another value."""
        tested = {self.name_at(self.target.refs[i][1], True) for i, word in enumerate(self.target.words)
                  if word >> 26 == 3 and i in self.target.refs and _tests_result(self.target.words[i + 2:i + 8])}
        out = []
        for n in range(2, len(self.text) + 1):
            lo, above = self.starts[n - 1], self.starts[n - 2]
            head = re.match(r'(\s*switch\s*\()(.*)\)\s*\{?\s*$', self.code[lo:self.starts[n] - 1])
            call = head and re.match(r'\s*([A-Za-z_]\w*\s*\(.*\))\s*;\s*$', self.code[above:lo - 1])
            if call and call[1].split('(')[0].strip() in tested and _runs_here(self.code[:above]):
                made = self.body.source[above + call.start(1):above + call.end(1)]
                out.append([(above, lo, ''), (lo + head.start(2), lo + head.end(2), made)])
        return out

    def _registers(self, back):
        """{the target's register: [(instruction, the C expression it holds there)]}, from the calls both make: `move $a0, $s0` beside `f(obj, 1)`;
        and the pointer the C stores through where both store."""
        out = {}
        for i, j in self.body.pairs.items():
            if i in self.calls and j in self.their_calls:
                spans = self._call(i)
                for n, value in self.their_calls[j].items():
                    if value and value[0] == 'copy' and spans and n < len(spans):
                        text = self.body.source[slice(*spans[n])].strip()
                        if re.fullmatch(r'(?:\([\w ]+\**\s*\)\s*)?[A-Za-z_]\w*', text):
                            out.setdefault(value[1], []).append((j, text))
            if self.body.words[i] >> 26 in MEMORY and i in self.lines and self.body.words[i] >> 21 & 31 not in STACK and i not in self.body.refs:
                line = self.code[self.starts[self.lines[i] - 1]:self.starts[self.lines[i]] - 1]
                pointers = set(re.findall(r'\b([A-Za-z_]\w*)\s*->', line)) | set(re.findall(r'M2C_FIELD\(\s*([A-Za-z_]\w*)\s*,', line))
                if len(pointers) == 1:
                    out.setdefault(self.target.words[j] >> 21 & 31, []).append((j, next(iter(pointers))))
        return out

    def _held(self, exprs, register, at):
        """The expression `register` holds at the target's instruction `at`: from a place nothing between sets the register again."""
        for seen, text in sorted(exprs.get(register, ()), key=lambda found: abs(found[0] - at)):
            lo, hi = sorted((seen, at))
            # (A value read at `seen` must not be what that instruction itself wrote; a call keeps only the saved registers.)
            between = self.target.words[lo:hi]
            if not any(mips_values.written(w) == register or mips_values.calls_out(w) and register not in mips_values.SAVED for w in between):
                return text
        return None


def _runs_here(before):
    """Whether a statement written after this code would be reached as one of its own: not the body of an `if` or `else`
    without braces, not between a `switch` and its first `case`, not after a jump out."""
    before = before.rstrip()
    if not before or before[-1] not in ';{}:':
        return False
    if before[-1] == '{':
        return not re.search(r'\bswitch\s*\([^{};]*\)\s*\{$', before)
    return not re.search(r'(?:^|[;{}:])\s*(?:break|continue|return\b[^;{}]*|goto\s+\w+)\s*;$', before)


def _tests_result(words):
    """Whether the code after a call branches on or range-checks what it returned ($v0, or a plain copy of it) before storing
    or working on it."""
    held = {2}
    for word in words:
        op, rs, rt, rd, funct = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31, word & 63
        if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) and (rs in held or op in (4, 5, 20, 21) and rt in held):
            return True
        if op in (10, 11) and rs in held or op == 0 and funct in (42, 43) and (rs in held or rt in held):
            return True
        if op == 0 and funct in (33, 37, 45) and 0 in (rs, rt) and (rs or rt) in held and rd:
            held.add(rd)
            continue
        if word and (rs in held or op in (0, 40, 41, 43) and rt in held):
            return False  # (stored, or worked on: kept, not switched on)
        held -= {rd if op == 0 else rt if 8 <= op <= 15 or 32 <= op <= 38 else 0}
    return False


def _closed(code, opening):
    """The index just past the brace closing the one at `opening`, or -1."""
    depth = 0
    for at in range(opening, len(code)):
        depth += (code[at] == '{') - (code[at] == '}')
        if depth == 0:
            return at + 1
    return -1
