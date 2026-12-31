"""A matched function the target has inlined, put back into the saved C as a `static inline` copy and a call.

A compiler that inlines a small function leaves its instructions as a run inside the caller, with other registers and without its entry
and return. The saved C of the caller then has those statements written out, and no local edit makes the parameter's copy and the frame the
inlined call left behind. Here the run is found by the kinds of its instructions, the call's arguments are what the target holds where the
matched function reads its parameters (arch/mips_flow.py), written in the saved C's own words, and the lines the run was compiled from
become the call. A record or matrix the function fills is one local of the caller's, and what only a result nobody reads was made of may be
missing from the run. The judge decides, as for every source of the look-alike fit (twin_fit_autopilot.py).
"""
from __future__ import annotations

import json
import re
import struct
import threading
from array import array
from collections import Counter, OrderedDict, defaultdict
from difflib import SequenceMatcher
from itertools import zip_longest

from ..arch.mips_flow import Flow, add
from ..forks import csource
from ..store import rows_of
from . import lookalike_profiles as literal_text
from . import regional_adapt, twin_evidence, twins
from .lookalike_donors import matched_version
from .twin_arms import _kind
from .twin_statements import Unwritten, partly, places
from .twin_statements import signature as signed

SHORTEST, LONGEST = 14, 400  # instructions of a function worth finding inlined
RUN = 5           # instructions in a row that count as one piece of evidence
CONTAINED = .55   # of its runs the target has
ALIKE = .8        # of its instructions, in order, in the run
SEEN = .6         # of them, when every load, store and call is there
NEAR = 6          # instructions the scheduler may have moved one of them by
DONORS = 8
FEW = .15         # of them, past a call of the caller's own, that only happen to look alike
REPEATS = 6       # times one function may be inlined in another
STARTS = 16       # sources judged for one function
PROJECTS = 2
_CACHE: OrderedDict = OrderedDict()  # project -> _Runs
_LOCK = threading.Lock()


class _Runs(dict):
    """{function id: its runs}, and the matched_version they were read at."""
    version = None


def core(words):
    """[(index, kind)] of a function's instructions without its entry, its return and what only fills a slot."""
    out = []
    for i, word in enumerate(words):
        op, base = word >> 26, word >> 21 & 31
        if word == 0 or word == 0x03e00008 or op in (8, 9) and base == 29 and word >> 16 & 31 == 29 \
                or base == 29 and op in (35, 43, 55, 63, 53, 61) and (word >> 16 & 31 in (*range(16, 24), 30, 31) or op in (53, 61)):
            continue
        out.append((i, _kind(word)))
    return out


def _runs(kinds):
    return {hash(tuple(kinds[k:k + RUN])) & (1 << 64) - 1 for k in range(len(kinds) - RUN + 1)}


def _indexed(store, proj, big):
    """{function id: its runs} of the project's matched functions; only new or changed ones are read, and nothing
    while the matched ones are the same (lookalike_donors.matched_version)."""
    version = matched_version(store, proj['id'])
    with _LOCK:
        held = _CACHE.setdefault((id(store), proj['id']), _Runs())
        _CACHE.move_to_end((id(store), proj['id']))
        while len(_CACHE) > PROJECTS:
            _CACHE.popitem(last=False)
        if version is not None and held.version == version:
            return dict(held)
        rows = rows_of(store, ('id', 'size'), "SELECT * FROM main.functions WHERE project_id=? AND status='matched' "
                       'AND n_insns BETWEEN ? AND ?', proj['id'], SHORTEST, LONGEST)
        wanted = [r['id'] for r in rows if r['id'] not in held]
        for start in range(0, len(wanted), 500):
            some = wanted[start:start + 500]
            for row in store.all(f"SELECT id,target FROM main.functions WHERE id IN ({','.join('?' * len(some))})", *some):
                held[row['id']] = array('Q', _runs([k for _, k in core(twin_evidence.words(row['target'] or b'', big))]))
        for gone in held.keys() - {r['id'] for r in rows}:
            del held[gone]
        held.version = version  # (taken before the read: a change made meanwhile is read next time)
        return dict(held)


def donors(net, proj, fn, words, contained=CONTAINED, count=DONORS):
    """[matched function row] whose runs the target has, the longest first; `contained`: how many of its own, `count`: rows at most."""
    store, kinds = net.project_store(proj['id']), [k for _, k in core(words)]
    if len(kinds) < SHORTEST:
        return []
    own, found = _runs(kinds), []
    for fid, runs in _indexed(store, proj, bool(proj['big_endian'])).items():
        if fid != fn['id'] and len(runs) >= SHORTEST - RUN and len(runs) < len(own):
            shared = sum(run in own for run in runs)
            if shared >= contained * len(runs):
                found.append((-shared, fid))
    rows = [store.one("SELECT * FROM functions WHERE id=? AND status='matched'", fid) for _, fid in sorted(found)[:count]]
    return [row for row in rows if row and row['matched_source'] and row['target']]


def _plain(word):
    """Whether an instruction only copies a register (`addu`, `or` or `daddu` with $zero) or loads a number (`addiu` or `ori` of $zero)."""
    return word >> 26 in (9, 13) and not word >> 21 & 31 or word >> 26 == 0 and word & 63 in (0x21, 0x25, 0x2d) and 0 in (word >> 16 & 31, word >> 21 & 31)


def region(theirs, ours):
    """(first, last, {donor's instruction: the target's}) of the run of the target that is the donor's code, or None."""
    found = _region(theirs, ours)
    if found or len(ours) <= 1.6 * len(theirs):
        return found
    # (the function's start can look like some earlier place more: only what is around its longest run)
    a, b = core(theirs), core(ours)
    long = SequenceMatcher(None, [k for _, k in a], [k for _, k in b], False).find_longest_match()
    if long.size < SHORTEST // 2:
        return None
    here, slack = b[long.b][0] - a[long.a][0], len(theirs) // 5
    low, high = max(0, here - slack), min(len(ours), here + len(theirs) + slack)
    found = _region(theirs, ours[low:high])
    return found and (found[0] + low, found[1] + low, {i: j + low for i, j in found[2].items()})


def _region(theirs, ours):
    a, b = core(theirs), core(ours)
    every = SequenceMatcher(None, [k for _, k in a], [k for _, k in b], False).get_matching_blocks()
    large = [m for m in every if m.size >= 3]
    # (short runs count between the long ones only: a load the caller already has in a register parts them)
    blocks = [m for m in every if m.size and large[0].a <= m.a <= large[-1].a] if large else []
    if not blocks:
        return None
    pairs = {a[m.a + k][0]: b[m.b + k][0] for m in blocks for k in range(m.size)}

    def enough():
        """Most of its instructions, or fewer when none a caller can see is missing: what a result nobody reads was made of is dropped."""
        seen = {i for i, _ in a if theirs[i] >> 26 in twin_evidence.LOADS | twin_evidence.STORES | {3}}
        if len(pairs) < CONTAINED * len(a):
            return False
        for i in sorted(seen - pairs.keys()):  # (one the scheduler moved is there too)
            place = pairs[min(pairs, key=lambda k: abs(k - i))]
            moved = [j for j in range(max(0, place - NEAR), min(len(ours), place + NEAR)) if j not in pairs.values()
                     and ours[j] >> 26 == theirs[i] >> 26 and ours[j] & 0xffff == theirs[i] & 0xffff]
            if moved:
                pairs[i] = min(moved, key=lambda j: abs(j - place))
        return len(pairs) >= ALIKE * len(a) or len(pairs) >= SEEN * len(a) and sum(1 + (theirs[i] >> 26 == 3) for i in seen) >= SHORTEST // 2 \
            and seen <= pairs.keys()
    where = {i: k for k, (i, _) in enumerate(b)}

    def first_ones():
        """The first instructions: a parameter's copy or a load the compiler widened another way stands among them."""
        start = min(pairs)
        at = where[pairs[start]] - 1
        for i, kind in reversed([(i, kind) for i, kind in a if i < start]):
            near = next((k for k in range(at, max(-1, at - 3), -1) if b[k][1] == kind and _plain(ours[b[k][0]]) == _plain(theirs[i])), None)
            if near is not None:
                pairs[i], at = b[near][0], near - 1

    first_ones()
    if not enough():
        return None
    # A call the donor doesn't make is the caller's: what few instructions look alike beyond it are not the donor's.
    for j in [j for j in range(min(pairs.values()), max(pairs.values())) if ours[j] >> 26 == 3 and j not in pairs.values()]:
        for beyond in ({i for i, at in pairs.items() if at > j}, {i for i, at in pairs.items() if at < j}):
            if len(beyond) <= FEW * len(a):
                for i in beyond:
                    del pairs[i]
                first_ones()  # (some of those are the donor's, only not where they looked alike first)
                break
    if not enough():
        return None
    first, last = min(pairs.values()), max(pairs.values())
    if sum(first <= i <= last for i, _ in b) > 1.3 * len(a):
        return None
    return first, last, pairs


def regions(theirs, ours):
    """Every run of the target that is the donor's code, in order."""
    out, todo = [], [(0, len(ours))]
    while todo and len(out) < REPEATS:
        low, high = todo.pop(0)
        found = region(theirs, ours[low:high]) if high - low >= SHORTEST else None
        if found:
            first, last = found[0] + low, found[1] + low
            # (the sine beside the cosine: what they call is all that differs)
            if not any(theirs[i] >> 26 == 3 and ours[j + low] >> 26 == 3 and theirs[i] != ours[j + low] for i, j in found[2].items()):
                out.append((first, last, {i: j + low for i, j in found[2].items()}))
            todo += [(low, first), (last + 1, high)]
    return sorted(out, key=lambda r: r[0])


def arguments(donor, target, pairs, named):
    """[the target's expressions for each of the donor's parameters, what most of the pairs say at the front]."""
    votes = defaultdict(list)

    def unify(theirs, ours, added=0):
        if not theirs or not ours:
            return
        if theirs[0] in ('param', 'fparam'):
            here = ('frame', ours[1] + added) if ours[0] == 'frame' else ours if not added else add(ours, ('int', added & 0xffffffff))
            votes[theirs[:2]].append(here)
        elif theirs[0] == ours[0] == 'load' and theirs[1] == ours[1]:
            unify(theirs[2], ours[2], ours[3] - theirs[3])
        elif theirs[0] == 'op' and theirs[1] == '+' and theirs[3][0] == 'int':  # (`n - 1` here and `i - 2` there: `i - 1` was passed)
            number = ours[3][1] if ours[0] == 'op' and ours[1] == '+' and ours[3][0] == 'int' else 0
            unify(theirs[2], ours[2] if number else ours, added + number - theirs[3][1])
        elif theirs[0] == ours[0] and theirs[0] in ('op', 'cast') and theirs[1] == ours[1]:
            for one, other in zip(theirs[2:], ours[2:]):
                unify(one, other)
    for i, j in sorted(pairs.items()):
        for mine, its in ((donor.stores, target.stores), (donor.loads, target.loads)):
            if i in mine and j in its and mine[i][0] == its[j][0]:
                unify(mine[i][1], its[j][1], its[j][2] - mine[i][2])
                if mine is donor.stores:
                    unify(mine[i][3], its[j][3])
        if i in donor.tests and j in target.tests:
            unify(donor.tests[i][0], target.tests[j][0])
        made, its = donor.defined.get(i), target.defined.get(j)
        if made and its and made[1][0] == 'op':  # (what the function works out from them)
            unify(made[1], its[1])
        if i in donor.calls and j in target.calls:
            for n, value in donor.calls[i].items():
                unify(value, target.calls[j].get(n))
    where = {name: key for key, name in places(named).items()}
    return [[value for value, _ in Counter(votes[where.get(name)]).most_common()] for name, _ in named]


def _address(load):
    base, offset = load[1:3]
    if base[0] == 'address' and isinstance(base[1], int):
        return base[1] + base[2] + offset & 0xffffffff
    return base[1] + offset & 0xffffffff if base[0] == 'int' else None


def constants(source, donor, target, found, read, symbols, big):
    """The donor's C with the numbers it reads from memory by a global's name written as numbers, where the target reads the same number from
    another place: every copy the compiler inlines keeps its own, which no name says."""
    def numbers(loads):
        return {(kind[0], at): bytes(read(at, kind[0]) or b'') for kind, at in ((load[0], _address(load)) for load in loads) if kind[2] and at}
    there = numbers(load for j, load in target.loads.items() if any(first <= j <= last for first, last, _ in found))
    values = {at: data for (size, at), data in numbers(donor.loads.values()).items()
              if len(data) == size and (size, at) not in there and data in there.values()}
    code, edits = regional_adapt._code_only(source), []
    for m in re.finditer(r'(?<![\w.>&])([A-Za-z_]\w*)\s*(?:\[\s*(\d+)\s*\])?(?!\w|\s*(?:[-+*/]?=(?!=)|\(|\[|\.|->|\+\+|--))', code):
        symbol = symbols.resolve(m[1])
        if symbol is None or re.search(r'\bextern\b[^;]*$', code[:m.start()].rsplit(';', 1)[-1]):
            continue
        sizes = [size for size in (8, 4) if len(values.get(symbol + int(m[2] or 0) * size) or b'') == size]
        if not sizes:
            continue
        number = twin_evidence._number(values[symbol + int(m[2] or 0) * sizes[0]], big)
        if number == number and abs(number) != float('inf'):
            text = repr(number) if sizes[0] == 8 else literal_text._float_text(int.from_bytes(struct.pack('>f', number), 'big'), 'f')
            edits.append((*m.span(), f'({text})' if number < 0 else text))
    return twin_evidence.replace(source, edits)


def globals_renamed(source, donor, fn, found, symbols):
    """The donor's C with the globals its inlined code reads by one address written as the ones the target reads at the
    same instruction: a copy kept the donor's own function pointer, `D_8023C890()` where the target calls `D_8023C770`."""
    def addresses(row):
        return {int(offset) // 4: int(address) for offset, _, address in json.loads(row['relocs'] or '[]')}
    theirs, ours = addresses(donor), addresses(fn)
    words, new = set(re.findall(r'\b[A-Za-z_]\w*\b', source)), defaultdict(set)
    for _, _, pairs in found:
        for i, j in pairs.items():
            if i in theirs and j in ours:
                name, offset = symbols.name_at(ours[j])
                for word in words:
                    if symbols.resolve(word) == theirs[i]:
                        new[word].add(name if not offset else None)
    return twins.apply(source, {word: next(iter(to)) for word, to in new.items()
                                if len(to) == 1 and None not in to and word not in to})


POINTER = re.compile(r'\bextern[ \t]+[A-Za-z_][\w \t*]*\(\s*\*\s*([A-Za-z_]\w*)\s*\)\s*\(([^()]*)\)\s*;[ \t]*\n?')


def any_arguments(source):
    """The C with a function pointer that is called with another number of arguments than it is declared with declared to
    take any: the copy of a donor calls `D_8023C770()` where the caller declares `M2C_UNK (*D_8023C770)(M2C_UNK)`, which
    does not compile."""
    code, edits = regional_adapt._code_only(source), []
    for m in POINTER.finditer(code):
        declared = 0 if m[2].strip() in ('', 'void') else m[2].count(',') + 1
        if not m[2].strip() or '...' in m[2]:
            continue
        counts = {len(found) for call in re.finditer(rf'(?<![\w.>]){m[1]}\s*\(', code)
                  if (found := twin_evidence._arguments(code, call.end() - 1)) is not None}
        if counts - {declared}:
            edits.append((*m.span(2), ''))
    return twin_evidence.replace(source, edits)


def helper(source, name, taken):
    """(the donor's file with the function a `static inline` of another name, that name), its types renamed where the caller's C has theirs."""
    span, code = csource.find(source, name), regional_adapt._code_only(source)
    if not span:
        return None
    new = f'{name}_inline'
    m = re.search(rf'\b{re.escape(name)}\s*\(', code[span[0]:span[1]])
    if not m:
        return None
    head = re.sub(r'^\s*(?:static\s+|inline\s+|__inline__\s+|__inline\s+)*', '', source[span[0]:span[0] + m.start()])
    text = source[:span[0]] + f'static __inline__ {head}{new}{source[span[0] + m.start() + len(name):span[1]]}\n'
    own = set(re.findall(r'\}\s*([A-Za-z_]\w*)\s*;', code[:span[0]])) | set(re.findall(r'\bstruct\s+([A-Za-z_]\w*)', code[:span[0]]))
    for word in own & taken:
        text = re.sub(rf'\b{re.escape(word)}\b', f'{word}_inline', text)
    return text, new


def _lines(writer, first, last, own=None):
    """(first C line, last C line) the run's instructions were compiled from, with whole blocks, or None; `own`: the target's
    instructions that are the donor's."""
    lines = sorted({writer.lines[writer.back[j]] for j in range(first, last + 1) if writer.back.get(j) in writer.lines})
    lo, hi = (writer.code.count('\n', 0, at) + 1 for at in (writer.code.index('{', writer.span[0]), writer.span[1] - 1))
    lines = [n for n in lines if lo < n < hi]
    while lines and re.match(r'\s*return\b', writer.text[lines[-1] - 1]):
        lines.pop()  # (what the caller returns is its own)
    # (nor is the call after the run, whose arguments the compiler sets among the run's last instructions)
    after = {writer.lines[i] for j, i in writer.back.items() if j > last and i in writer.lines}
    calls = {j: writer.lines.get(writer.back.get(j)) for j in range(first, last + 1) if writer.target.words[j] >> 26 == 3}
    made = {n for j, n in calls.items() if own is None or j in own}
    while lines and lines[-1] in (after | set(calls.values())) - made and re.search(r'\w\s*\(', writer.text[lines[-1] - 1]):
        lines.pop()
    if not lines:
        return None
    before = {writer.lines[i] for j, i in writer.back.items() if j < first and i in writer.lines}
    # (a line the target's code before the run is made of too is the caller's own)
    start = next((n for n in lines if n > max((b for b in before if b < lines[-1]), default=0)), None)
    if start is None:
        return None
    end = lines[-1]
    for _ in range(40):
        text = writer.text[start - 1:end]
        depth = low = 0
        for c in ''.join(text):
            depth += (c == '{') - (c == '}')
            low = min(low, depth)
        if low < 0:
            start -= 1
        elif depth > 0:
            end += 1
        else:
            return start, end
        if not lo < start <= end < hi:
            return None
    return None


def _caller_s(writer, start, end, result):
    """The caller's own lines among the replaced ones, for in front of the call: a label something outside jumps to, and a local set there
    that is read after them. An outer loop's head and its second counter sit between the inlined function's first instructions."""
    code, kept, depth = writer.code, [], 0
    inside, outside = code[start:end], code[writer.span[0]:start] + code[end:writer.span[1]]
    for line in inside.split('\n'):
        label = re.fullmatch(r'\s*([A-Za-z_]\w*)\s*:\s*;?\s*', line)
        made = re.fullmatch(r'\s*([A-Za-z_]\w*)\s*=(?!=)([^;]*);\s*', line)
        if not depth and label and label[1] != 'default' and re.search(rf'\bgoto\s+{label[1]}\s*;', outside):
            kept.append(line)
        elif not depth and made and not re.match(rf'\s*{made[1]}\s*=', result or ' ') and '(' not in re.sub(r'\([\w ]*\*?\s*\)', '', made[2]):
            after = re.search(rf'(?<![\w.>]){made[1]}\b(\s*=(?!=))?', code[end:writer.span[1]])
            reads = '|'.join(re.findall(r'[A-Za-z_]\w*', made[2]))
            changed = reads and re.search(rf'(?m)^\s*(?:{reads})\s*[-+*/|&^]?=(?!=)', inside)
            if after and not after[1] and not changed:
                kept.append(line)
        depth += line.count('{') - line.count('}')
    return kept


def sources(net, proj, fn, fit, source, inside=None):
    """[the saved C with the lines of an inlined matched function a call of a copy of it]"""
    inside = donors(net, proj, fn, fit.target.words) if inside is None else inside
    out, skipped = _sources(net, proj, fn, fit, source, inside)
    if skipped:  # (lines an earlier one took: two that are alike, and the second is the one inlined. It goes first once)
        other = _sources(net, proj, fn, fit, source, sorted(inside, key=lambda one: one['name'] not in skipped))[0]
        out = [made for pair in zip_longest(out, other) for made in pair if made is not None]
    return list(dict.fromkeys(out))[:STARTS]


def _sources(net, proj, fn, fit, source, inside):
    """(the sources in one order of the donors, the names of those that found their lines taken)."""
    read = fit.described(source) if inside else None
    if read is None:
        return [], set()
    (body, writer), big, taken = read, bool(proj['big_endian']), []
    held, symbols, each, records = _locals(writer), net.symbols(proj['id']), [], []
    skipped = set()
    for donor in inside:
        words, copy = twin_evidence.words(donor['target'], big), f'{donor["name"]}_inline'
        signature, flow, edits = signed(donor['matched_source'], donor['name']), Flow(words, {}, donor['name']), []
        found = regions(words, fit.target.words) if signature else []
        for first, last, pairs in found:
            lines = _lines(writer, first, last, set(pairs.values()))
            if not lines:
                continue
            if any(lines[0] <= end and start <= lines[1] for start, end in taken):
                skipped.add(donor['name'])
                continue
            given = arguments(flow, fit.flow, pairs, signature[2])
            writer.members, writer.declared = {}, {}
            own = _records(fit, writer, donor, signature[2], given)
            try:
                call = f'{copy}({", ".join(_first(writer, values, held, lines) for values in given)});'
            except (Unwritten, RecursionError):
                continue
            start, end = writer.starts[lines[0] - 1], writer.starts[lines[1]]
            taken.append(lines)
            records += [r for r in own if r not in records]
            places = []
            for result in _results(writer, start, end, signature[1]):
                kept = _caller_s(writer, start, end, result)
                filled = [line for line in kept if own and re.match(r'\s*sp[0-9A-F]+\s*=', line)]  # (of the record the call fills)
                before = ''.join(f'{line}\n' for line in kept if line not in filled)
                places.append((start, end, f'{before}    {result}{call}\n' + ''.join(f'{line}\n' for line in filled)))
            edits.append(places)
        # (one the last round already called is there; its other places can still become calls)
        there = re.search(rf'\b{re.escape(copy)}\b', body.source)
        text = constants(donor['matched_source'], flow, fit.flow, found, fit.read, symbols, big) if edits else ''
        text = globals_renamed(text, donor, fn, found, symbols) if edits else text
        made = None if there or not edits else helper(text, donor['name'], set(re.findall(r'[A-Za-z_]\w*', writer.code + fit.header)))
        if edits and (there or made):
            each.append((copy, made and made[0], edits))
    # Every place at once, each function's places, then one place at a time and the other locals a result may go to.
    ways = [[(k, places[0]) for k, (_, _, edits) in enumerate(each) for places in edits]] if len(each) > 1 else []
    for k, (_, _, edits) in enumerate(each):
        ways += [[(k, places[0]) for places in edits], *([(k, place)] for places in edits for place in places)]
    out = []
    for way in ways:
        source = unread(writer.made([edit for _, edit in way]), fn['name'])
        for k in dict.fromkeys(k for k, _ in way):
            if each[k][1]:
                copied, source = once(each[k][1], source, fn['name'], fit.header)
                at = (signed(source, fn['name']) or (0,))[0]
                source = source[:at] + copied + source[at:]
                source = any_arguments(source)
        # (a type the copy had to rename: the caller has another of its name)
        def typed(kind, source=source):
            return f'{kind}_inline' if re.search(rf'\}}\s*{re.escape(kind)}_inline\s*;', source) else kind
        source = framed(source, fn['name'], [(name, typed(kind), at, size, [(*part[:2], typed(part[2]), part[3]) for part in parts], table)
                                             for name, kind, at, size, parts, table in records if re.search(rf'\b{name}\b', source)])
        for over in (taken_over(source, fn['name']), source):
            for k in dict.fromkeys(k for k, _ in way):
                over = direct(over, fn['name'], each[k][0])
            out.append(over)
        out.append(source)
    # and each of these with the copies narrow, the first of them first
    for source in list(dict.fromkeys(out))[:STARTS // 2]:
        for copy in dict.fromkeys(k[0] for k in each):
            source = narrowed(source, fn['name'], copy) or source
        out.append(source)
    return list(dict.fromkeys(out))[:STARTS], skipped


def direct(source, function, called):
    """The C with an argument of a call that a local was set to for it alone written in the call: the copy's parameter is that local."""
    for _ in range(4 * REPEATS):
        span, code = csource.find(source, function), regional_adapt._code_only(source)
        edit = _written_in(source, code, span, called) if span else None
        if edit is None:
            break
        source = unread(twin_evidence.replace(source, edit), function)
    return source


def _written_in(source, code, span, called):
    body = code[span[0]:span[1]]
    for call in re.finditer(rf'\b{re.escape(called)}\s*\(', body):
        for low, high in twin_evidence._arguments(body, call.end() - 1) or ():
            name = body[low:high].strip()
            if not name.isidentifier():
                continue
            use = rf'(?<![\w.>]){name}\b'
            made = next((m for m in re.finditer(rf'^[ \t]*{name}\s*=(?!=)\s*([^;]*);[ \t]*\n\s*(?=\S)', body[:call.start() + 1], re.M)
                         if m.end() == call.start()), None)
            after = made and re.search(rf'{use}(\s*=(?!=))?', body[high:])
            if made and len(re.findall(use, body[call.start():high])) == 1 and (not after or after[1]):
                # (set just before, passed, and set again or not read afterwards; the space before the call stays)
                end = made.start() + made[0].index('\n') + 1
                return [(span[0] + made.start(), span[0] + end, ''),
                        (span[0] + low, span[0] + high, (' ' if body[low] == ' ' else '') + source[span[0] + made.start(1):span[0] + made.end(1)])]
    return None


def taken_over(source, function):
    """The C with each local that goes on from a parameter nothing reads afterwards (`p = arg + 1;`) that parameter itself."""
    read = signed(source, function)
    for name, _ in read[2] if read else ():
        span, code = csource.find(source, function), regional_adapt._code_only(source)
        body = code[span[0]:span[1]]
        m = re.search(rf'^([ \t]*)([A-Za-z_]\w*)\s*=\s*{re.escape(name)}\s*(?:([+-])\s*(\w+)\s*)?;', body, re.M)
        if not m or re.search(rf'(?<![\w.>]){re.escape(name)}\b', body[m.end():]) or re.search(rf'(?<![\w.>]){m[2]}\s*[-+*/|&^]?=(?!=)', body[:m.start()]):
            continue
        declared = re.search(rf'^[ \t]+[A-Za-z_][\w \t*]*[ \t*]{m[2]}\s*;[ \t]*\n', body[:m.start()], re.M)
        if not declared:
            continue
        rest = re.sub(rf'(?<![\w.>]){m[2]}\b', name, source[span[0] + m.end():span[1]])
        source = (source[:span[0] + declared.start()] + source[span[0] + declared.end():span[0] + m.start()]
                  + (f'{m[1]}{name} {m[3]}= {m[4]};' if m[3] else '') + rest + source[span[1]:])
    return source


DECLARED = re.compile(r'(?:^|(?<=;))(?!\s*(?:typedef|return|static|else|goto|struct\s+\w+\s*;))[ \t]*(?:extern[ \t]+)?[A-Za-z_][\w \t*]*?[ \t*]([A-Za-z_]\w*)'
                      r'[ \t]*(?:\([^;{}]*\)|(?:\[[^\]\n]*\])*)[ \t]*;(?:[ \t]*\n)?', re.M)


def once(copied, caller, function, header):
    """(the copy's text, the caller's) with each global and callee both declare declared once: as the copy has it, unless the header or the
    rest of the caller uses the name too."""
    ends = csource.find(caller, function)
    own = {m[1]: m for m in DECLARED.finditer(regional_adapt._code_only(caller), 0, ends[0] if ends else len(caller))}
    code, drop_own, drop_copied = regional_adapt._code_only(caller), [], []
    for m in DECLARED.finditer(regional_adapt._code_only(copied)):
        if '{' in copied[:m.start()] and copied[:m.start()].count('{') != copied[:m.start()].count('}'):
            continue
        if m[1] in own and len(re.findall(rf'\b{re.escape(m[1])}\b', code)) == 1:
            drop_own.append((*own[m[1]].span(), ''))
        elif m[1] in own or re.search(rf'\b{re.escape(m[1])}\b', header):
            drop_copied.append((*m.span(), ''))
    names = re.compile(r'\btypedef\s+[^;{}()]*?\b(\w+)\s*;[ \t]*\n?')  # (a plain name for a type; a record's is renamed in `helper`)
    held = {m[1] for m in names.finditer(code, 0, ends[0] if ends else len(code))}
    drop_copied += [(*m.span(), '') for m in names.finditer(regional_adapt._code_only(copied)) if m[1] in held]
    # (a function pointer is declared once too: the caller's, or the header's, with its own return type)
    pointers = {m[1] for text in (code[:ends[0]] if ends else code, header) for m in POINTER.finditer(text)}
    drop_copied += [(*m.span(), '') for m in POINTER.finditer(regional_adapt._code_only(copied)) if m[1] in pointers]
    return twin_evidence.replace(copied, sorted(drop_copied)), twin_evidence.replace(caller, drop_own)


def unread(source, function):
    """The C without the locals of the function that nothing reads any more: a constant loaded for the lines now in the copy."""
    for _ in range(12):
        span, code = csource.find(source, function), regional_adapt._code_only(source)
        body = code[span[0]:span[1]] if span else ''
        for m in re.finditer(r'^[ \t]+(?:(?:unsigned|signed|const|volatile|struct)\s+)*[A-Za-z_]\w*[ \t*]+([A-Za-z_]\w*)\s*(?:=\s*[^;(]*)?;[ \t]*\n', body, re.M):
            uses = list(re.finditer(rf'(?<![\w.>]){m[1]}\b', body))
            sets = list(re.finditer(rf'^[ \t]*{m[1]}\s*=(?!=)[^;()]*;[ \t]*\n', body, re.M))
            if m[0].split()[0] != 'return' and len(uses) == 1 + len(sets):
                source = twin_evidence.replace(source, [(span[0] + e.start(), span[0] + e.end(), '') for e in (m, *sets)])
                break
        else:
            return source
    return source


def _locals(writer):
    """{the target's value: [(the local the saved C sets to it, the line)]}, by the last instruction of each `x = ...;`."""
    out, last = {}, {}
    for i, n in sorted(writer.lines.items()):
        if i in writer.ours.defined:
            last[n] = i
    for n, i in last.items():
        made = re.match(r'\s*([A-Za-z_]\w*)\s*=(?!=)([^;]*);\s*$', writer.text[n - 1]) if n <= len(writer.text) else None
        j = writer.body.pairs.get(i)
        if made and partly(made[2], writer.ours.defined[i][1]):
            continue
        if made and j in writer.theirs.defined:
            out.setdefault(writer.theirs.defined[j][1], []).append((made[1], n))
    return out


def _first(writer, values, held, lines):
    """The first of the values that can be written; a local only the replaced lines set is no name for one."""
    def sets(name):
        return [lines[0] <= n <= lines[1] for n, text in enumerate(writer.text, 1) if re.match(rf'\s*{name}\s*=(?!=)', text)]

    for value in values:
        name = value[0] not in ('param', 'fparam') and next((name for name, n in held.get(value, ()) if not lines[0] <= n <= lines[1]), None)
        if name:
            return name
        keep, inside = writer.names, lambda name: name.isidentifier() and any(sets(name)) and all(sets(name))
        writer.names = {**{v: next((name for name, n in made if not lines[0] <= n <= lines[1]), None) for v, made in held.items()
                           if v[0] not in ('int', 'float', 'param', 'fparam')}, **keep}
        writer.names = {v: name for v, name in writer.names.items() if name and not inside(name)}
        try:
            return writer.write(value)
        except Unwritten:
            continue
        finally:
            writer.names = keep
    raise Unwritten


RECORD = 'inlinedRecord'
WORDS = ('s32', 'int', 'long', 'u32', 'unsigned int')
NARROW = r's16|u16|s8|u8|short|unsigned\s+short|unsigned\s+char|signed\s+char'
ELEMENTS = {'f32': 4, 'float': 4, 's32': 4, 'int': 4, 'u32': 4, 's16': 2, 'short': 2, 'u16': 2}
SLOT = r'(?P<kind>(?:unsigned\s+|signed\s+|struct\s+)?[A-Za-z_]\w*\s*\**)\s*sp(?P<at>[0-9A-F]+)\s*(?:\[\s*(?P<count>\w+)\s*\])?\s*;'


def _apart(source):
    """The source with each member of a record declared for itself: `f32 x, y;` as `f32 x; f32 y;`."""
    def record(m):
        return re.sub(r'((?:struct\s+)?[A-Za-z_]\w*(?:\s+[A-Za-z_]\w*)*?)\s+([A-Za-z_]\w*(?:\s*\[\w+\])*(?:\s*,\s*[A-Za-z_]\w*(?:\s*\[\w+\])*)+)\s*;',
                      lambda d: ' '.join(f'{d[1]} {name.strip()};' for name in d[2].split(',')), m[0])
    return re.sub(r'\bstruct\b[^{};()]*\{[^{}]*\}', record, source)


def _records(fit, writer, donor, named, given):
    """[(the record's name, its type, where it starts above $sp, its size, its members)] for the record pointers of a donor that are given the caller's own
    frame: m2c splits such a record into an array for each run of members, and none of them is the whole one the function takes."""
    bottom = min((state[29][1] for state in writer.theirs.before if state and state.get(29, ('',))[0] == 'frame'), default=0)
    written = _apart(donor['matched_source'])
    items, out = regional_adapt.structs(written), []
    given_as = signed(donor['matched_source'], donor['name'])[3]
    for (parameter, kind), values in zip(named, given):
        pointed = re.fullmatch(r'(?:struct\s+)?([A-Za-z_]\w*)\s*\*', kind)
        where = next((v[1] for v in values if v[0] == 'frame'), None)
        k = next((k for k, item in enumerate(items) if pointed and item.type.split()[-1] == pointed[1]), None)
        table = re.search(rf'\b{re.escape(parameter)}\s*((?:\[\s*\d+\s*\]\s*)+)', donor['matched_source'][slice(*given_as)])
        word = kind.rstrip('* ')
        if where is not None and table and word in ELEMENTS:  # (`float mf[4][4]`: a matrix of the caller's own)
            size = ELEMENTS[word]
            for count in re.findall(r'\d+', table[1]):
                size *= int(count)
            name = f'{RECORD}{len(out) or ""}'
            out.append((name, word, where - bottom, size, [(0, size, word, '')], table[1].strip()))
            writer.names['frame', where] = name
            continue
        if where is None or k is None:
            continue
        sizes = fit.struct_sizes(written, items)
        if sizes:
            name = f'{RECORD}{len(out) or ""}'
            parts = [(at, size, re.sub(rf'\s*\b{re.escape(member)}\s*$', '', declared).strip(), member)
                     for (at, size), (declared, member) in zip(sizes[k][0], items[k].members)]
            out.append((name, items[k].type, where - bottom, sizes[k][1], parts, ''))
            writer.names['frame', where] = f'&{name}'
    return out


def narrowed(source, function, called):
    """The source with a `static inline` copy that returns a narrow local (`s16 i; ... return i;` from an `s32` function) of that local's
    type, and the caller's locals that take the result of it too, or None. Out of line the wider type only shows as an extension at the end;
    inlined, the result is another value extended at each return, where the target keeps the local itself."""
    span = csource.find(source, called)
    code = regional_adapt._code_only(source)
    m = span and re.search(rf'\bstatic\s+(?:__)?inline(?:__)?\s+([A-Za-z_][\w ]*?)\s+{re.escape(called)}\s*\(', code[span[0]:span[1]])
    if not m or re.sub(r'\s+', ' ', m[1]) not in WORDS:
        return None
    returned = set(re.findall(r'\breturn\s*\(?\s*([A-Za-z_]\w*)\s*\)?\s*;', code[span[0]:span[1]]))
    kinds = {name: re.search(rf'(?m)[{{;]\s*({NARROW})\s+(?:[A-Za-z_]\w*\s*,\s*)*{name}\s*[;,=]', code[span[0]:span[1]]) for name in returned}
    found = {k[1] for k in kinds.values() if k}
    if len(found) != 1 or None in kinds.values():
        return None
    kind = found.pop()
    source = source[:span[0] + m.start(1)] + kind + source[span[0] + m.end(1):]
    lo, hi = csource.find(source, function)
    body = source[lo:hi]
    for name in set(re.findall(rf'(?<![\w.>])([A-Za-z_]\w*)\s*=\s*{re.escape(called)}\s*\(', body)):
        body = re.sub(rf'(?m)^(\s*)(?:{"|".join(WORDS)})(\s+{name}\s*;)', rf'\g<1>{kind}\g<2>', body, count=1)
    return source[:lo] + body + source[hi:]


def _floats(source, kind, depth=0):
    """Whether a type is `f32`, or a record of nothing else."""
    if kind in ('f32', 'float'):
        return True
    record = depth < 4 and re.search(rf'\{{([^{{}}]*)\}}\s*{re.escape(kind)}\s*;', source)
    kinds = re.findall(r'(?:^|;)\s*(?:struct\s+)?([A-Za-z_]\w*)', record[1]) if record else []
    return bool(kinds) and all(_floats(source, part, depth + 1) for part in kinds)


def framed(source, function, records):
    """The source with the frame words m2c made arrays of, `sp10[3]`, as words of the records they are part of."""
    for name, kind, at, size, parts, table in records:
        span = csource.find(source, function)
        body, kinds = source[span[0]:span[1]], {}

        def declared(m, at=at, size=size, kinds=kinds):
            start = int(m['at'], 16)
            if not at <= start < at + size or m['kind'].split()[0] in ('return', 'goto'):
                return m[0]
            kinds[m['at']] = m['kind'].strip(), start - at, bool(m['count'])
            return ''
        body = re.sub(rf'(?m)^[ \t]*{SLOT}[ \t]*$', declared, body)

        def used(m, name=name, kinds=kinds, parts=parts, body=body, source=source):
            if m['at'] not in kinds:
                return m[0]
            word, offset, array = kinds[m['at']]
            if word in WORDS and any(low <= offset < low + length and _floats(source, part) for low, length, part, _ in parts) \
                    and not re.search(rf'(?<![\w.>])sp{m["at"]}\s*(?:\[[^\]]*\]\s*)?=(?!=)', body):
                word = 'f32' if re.search(r'\bf32\b', source) else 'float'  # (m2c's guess for what is only copied)
            place = f'(({word} *) ((char *) &{name} + {offset:#x}))'
            return place if array else f'(&*{place})' if m[1] else f'(*{place})'
        body = re.sub(r'(&\s*)?(?<![\w.>])sp(?P<at>[0-9A-F]+)\b', used, body)
        if not kinds:
            continue
        body = body if table else _copied(body, name, parts)
        opening = body.index('{') + 1
        source = source[:span[0]] + body[:opening] + f'\n    {kind} {name}{table};' + body[opening:] + source[span[1]:]
    return source


def _copied(body, name, parts):
    """The body with a member that is a record itself assigned as one where the draft copies its words one after another: GCC moves a record
    through the general registers, the words of a float array through the float ones."""
    word = rf'\(\(\w+ \*\) \(\(char \*\) &{name} \+ (0x[0-9a-f]+)\)\)\[(\w+)\] = ([A-Za-z_]\w*)\[(\w+)\]'
    for m in reversed(list(re.finditer(rf'{word}(?:\s*([,;])\s*{word})+', body))):
        words = [(int(a, 0) + 4 * int(b, 0), array, int(c, 0)) for a, b, array, c in re.findall(word, m[0]) if b.isdigit() and c.isdigit()]
        part = next((p for p in parts if p[0] == words[0][0] and p[1] == 4 * len(words) and p[2]), None) if words else None
        in_order = [(words[0][0] + 4 * k, words[0][1], words[0][2] + k) for k in range(len(words))]
        if part and words == in_order and len(words) == len(re.findall(word, m[0])):
            array, first = words[0][1:]
            body = body[:m.start()] + f'{name}.{part[3]} = *({part[2]} *) {f"&{array}[{first}]" if first else array}' + body[m.end():]
    return body


def _results(writer, first, last, returns):
    """What the call's result may be assigned to: the local the lines set last that the rest of the function reads, another one, nothing."""
    if re.search(r'\bvoid\s*$', returns):
        return ['']
    made = re.findall(r'(?<![\w.>])([A-Za-z_]\w*)\s*(?:[+\-*/&|^]|<<|>>)?=(?!=)', writer.code[first:last])
    own = re.findall(r'(?m)^\s*(?!return\b|goto\b|else\b)(?:[A-Za-z_]\w*[ \t]+)+\**[ \t]*([A-Za-z_]\w*)\s*(?:=(?!=)[^;]*)?;', writer.code[first:last])
    made = [name for name in made if name not in own]  # (declared in there: gone with them)
    later = writer.code[last:writer.span[1]]
    # (a local the lines only set to a number once is a counter of the caller's, when they work out another)
    counted = [name for name in made if made.count(name) == 1 and re.search(rf'(?<![\w.>]){name}\s*=\s*\w+\s*;', writer.code[first:last])]
    made = [name for name in reversed(made) if name not in counted] or made[::-1]
    return [*(f'{name} = ' for name in dict.fromkeys(made) if re.search(rf'(?<![\w.>]){name}\b', later)), ''][:3]
