"""A matched function the target has inlined, put back into the saved C as a `static inline` copy and a call.

A compiler that inlines a small function leaves its instructions as a run inside the caller, with other registers and without its entry
and return. The saved C of the caller then has those statements written out, and no local edit makes the parameter's copy and the frame the
inlined call left behind. Here the run is found by the kinds of its instructions, the call's arguments are what the target holds where the
matched function reads its parameters (arch/mips_flow.py), written in the saved C's own words, and the lines the run was compiled from
become the call. The judge decides, as for every source of the look-alike fit (twin_fit_autopilot.py).
"""
from __future__ import annotations

import re
import threading
from array import array
from collections import OrderedDict, defaultdict
from difflib import SequenceMatcher

from ..arch.mips_flow import Flow
from ..forks import csource
from . import regional_adapt, twin_evidence
from .twin_arms import _kind
from .twin_statements import Unwritten
from .twin_statements import signature as signed

SHORTEST, LONGEST = 14, 400  # instructions of a function worth finding inlined
RUN = 5           # instructions in a row that count as one piece of evidence
CONTAINED = .55   # of its runs the target has
ALIKE = .8        # of its instructions, in order, in the run
DONORS = 3
PROJECTS = 2
_CACHE: OrderedDict = OrderedDict()  # project -> {function id: (hash of its code, its runs)}
_LOCK = threading.Lock()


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
    """{function id: its runs} of the project's matched functions; only new or changed ones are read."""
    with _LOCK:
        held = _CACHE.setdefault((id(store), proj['id']), {})
        _CACHE.move_to_end((id(store), proj['id']))
        while len(_CACHE) > PROJECTS:
            _CACHE.popitem(last=False)
        rows = store.all("SELECT id,size FROM main.functions WHERE project_id=? AND status='matched' AND n_insns BETWEEN ? AND ?",
                         proj['id'], SHORTEST, LONGEST)
        wanted = [r['id'] for r in rows if r['id'] not in held]
        for start in range(0, len(wanted), 500):
            some = wanted[start:start + 500]
            for row in store.all(f"SELECT id,target FROM main.functions WHERE id IN ({','.join('?' * len(some))})", *some):
                held[row['id']] = array('Q', _runs([k for _, k in core(twin_evidence.words(row['target'] or b'', big))]))
        for gone in held.keys() - {r['id'] for r in rows}:
            del held[gone]
        return dict(held)


def donors(net, proj, fn, words):
    """[matched function row] whose runs the target has, the longest first."""
    store, kinds = net.project_store(proj['id']), [k for _, k in core(words)]
    if len(kinds) < SHORTEST:
        return []
    own, found = _runs(kinds), []
    for fid, runs in _indexed(store, proj, bool(proj['big_endian'])).items():
        if fid != fn['id'] and len(runs) >= SHORTEST - RUN and len(runs) < len(own):
            shared = sum(run in own for run in runs)
            if shared >= CONTAINED * len(runs):
                found.append((-shared, fid))
    rows = [store.one("SELECT * FROM functions WHERE id=? AND status='matched'", fid) for _, fid in sorted(found)[:DONORS]]
    return [row for row in rows if row and row['matched_source'] and row['target']]


def region(theirs, ours):
    """(first, last, {donor's instruction: the target's}) of the run of the target that is the donor's code, or None."""
    a, b = core(theirs), core(ours)
    blocks = [m for m in SequenceMatcher(None, [k for _, k in a], [k for _, k in b], False).get_matching_blocks() if m.size >= 3]
    if not blocks or sum(m.size for m in blocks) < ALIKE * len(a):
        return None
    pairs = {a[m.a + k][0]: b[m.b + k][0] for m in blocks for k in range(m.size)}
    # The first instructions: a parameter's copy or a load the compiler widened another way stands among them.
    at = blocks[0].b - 1
    for i, kind in reversed(a[:blocks[0].a]):
        near = next((k for k in range(at, max(-1, at - 3), -1) if b[k][1] == kind), None)
        if near is not None:
            pairs[i], at = b[near][0], near - 1
    first, last = min(pairs.values()), b[blocks[-1].b + blocks[-1].size - 1][0]
    if sum(first <= i <= last for i, _ in b) > 1.3 * len(a):
        return None
    return first, last, pairs


def arguments(donor, target, pairs, count):
    """[the target's expressions for each of the donor's `count` parameters, what it holds first at the front]."""
    votes = defaultdict(list)

    def unify(theirs, ours, added=0):
        if not theirs or not ours:
            return
        if theirs[0] in ('param', 'fparam'):
            votes[theirs[:2]].append(ours if not added else ('op', '+', ours, ('int', added & 0xffffffff)))
        elif theirs[0] == ours[0] == 'load' and theirs[1] == ours[1]:
            unify(theirs[2], ours[2], ours[3] - theirs[3])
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
        if i in donor.calls and j in target.calls:
            for n, value in donor.calls[i].items():
                unify(value, target.calls[j].get(n))
    return [list(dict.fromkeys(votes['param', n])) for n in range(count)]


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


def _lines(writer, first, last):
    """(first C line, last C line) the run's instructions were compiled from, with whole blocks, or None."""
    lines = sorted({writer.lines[writer.back[j]] for j in range(first, last + 1) if writer.back.get(j) in writer.lines})
    lo, hi = (writer.code.count('\n', 0, at) + 1 for at in (writer.code.index('{', writer.span[0]), writer.span[1] - 1))
    lines = [n for n in lines if lo < n < hi]
    while lines and re.match(r'\s*return\b', writer.text[lines[-1] - 1]):
        lines.pop()  # (what the caller returns is its own)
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


def sources(net, proj, fn, fit, source, inside=None):
    """[the saved C with the lines of an inlined matched function a call of a copy of it]"""
    inside = donors(net, proj, fn, fit.target.words) if inside is None else inside
    read = fit.described(source) if inside else None
    if read is None:
        return []
    (body, writer), out, big = read, [], bool(proj['big_endian'])
    held = _locals(writer)
    for donor in inside:
        words = twin_evidence.words(donor['target'], big)
        found = region(words, fit.target.words)
        lines = _lines(writer, *found[:2]) if found else None
        if not lines or re.search(rf'\b{re.escape(donor["name"])}_inline\b', body.source):
            continue
        taken = set(re.findall(r'[A-Za-z_]\w*', writer.code + fit.header))
        made, signature = helper(donor['matched_source'], donor['name'], taken), None
        if made:
            signature = signed(donor['matched_source'], donor['name'])
        if not signature:
            continue
        given = arguments(Flow(words, {}, donor['name']), fit.flow, found[2], len(signature[2]))
        writer.members, writer.declared = {}, {}
        try:
            call = f'{made[1]}({", ".join(_first(writer, values, held) for values in given)});'
        except (Unwritten, RecursionError):
            continue
        first, last = writer.starts[lines[0] - 1], writer.starts[lines[1]]
        for result in _results(writer, first, last, signature[1]):
            copied, source = once(made[0], unread(writer.made([(first, last, f'    {result}{call}\n')]), fn['name']), fn['name'], fit.header)
            at = (signed(source, fn['name']) or (0,))[0]
            source = source[:at] + copied + source[at:]
            for one in (direct(taken_over(source, fn['name']), fn['name'], made[1]), direct(source, fn['name'], made[1]), source):
                if one not in out:
                    out.append(one)
    return out


def direct(source, function, called):
    """The C with an argument of the call that a local was set to for it alone written in the call: the copy's parameter is that local."""
    for _ in range(4):
        span, code = csource.find(source, function), regional_adapt._code_only(source)
        body = code[span[0]:span[1]] if span else ''
        call = re.search(rf'\b{re.escape(called)}\s*\(', body)
        for lo, hi in (twin_evidence._arguments(body, call.end() - 1) or ()) if call else ():
            name = body[lo:hi].strip()
            sets = [m for m in re.finditer(rf'^[ \t]*{re.escape(name)}\s*=(?!=)\s*([^;]*);[ \t]*\n', body[:call.start()], re.M)] if name.isidentifier() else []
            if len(sets) != 1 or len(re.findall(rf'(?<![\w.>]){name}\b', body)) != 3 or body[sets[0].end():call.start()].strip():
                continue  # (declared, set just before, passed)
            value = source[span[0] + sets[0].start(1):span[0] + sets[0].end(1)]
            source = unread(twin_evidence.replace(source, [(span[0] + sets[0].start(), span[0] + sets[0].end(), ''),
                                                           (span[0] + lo, span[0] + hi, (' ' if lo and body[lo] == ' ' else '') + value)]), function)
            break
        else:
            return source
    return source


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


DECLARED = re.compile(r'^(?!\s*(?:typedef|return|static|else|goto|struct\s+\w+\s*;))[ \t]*(?:extern[ \t]+)?[A-Za-z_][\w \t*]*?[ \t*]([A-Za-z_]\w*)[ \t]*(?:\([^;{}]*\)|(?:\[[^\]\n]*\])*)[ \t]*;[^\n]*\n', re.M)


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
    """{the target's value: the local the saved C sets to it}, by the last instruction of each `x = ...;`."""
    out, last = {}, {}
    for i, n in sorted(writer.lines.items()):
        if i in writer.ours.defined:
            last[n] = i
    for n, i in last.items():
        made = re.match(r'\s*([A-Za-z_]\w*)\s*=(?!=)[^;]*;\s*$', writer.text[n - 1]) if n <= len(writer.text) else None
        j = writer.body.pairs.get(i)
        if made and j in writer.theirs.defined:
            out.setdefault(writer.theirs.defined[j][1], made[1])
    return out


def _first(writer, values, held):
    for value in values:
        if value in held:
            return held[value]
        try:
            return writer.write(value)
        except Unwritten:
            continue
    raise Unwritten


def _results(writer, first, last, returns):
    """What the call's result may be assigned to: nothing, or a local the lines set and the rest of the function reads."""
    if re.search(r'\bvoid\s*$', returns):
        return ['']
    made = re.findall(r'(?<![\w.>])([A-Za-z_]\w*)\s*(?:[+\-*/&|^]|<<|>>)?=(?!=)', writer.code[first:last])
    later = writer.code[last:writer.span[1]]
    return ['', *(f'{name} = ' for name in dict.fromkeys(made) if re.search(rf'(?<![\w.>]){name}\b', later))][:3]
