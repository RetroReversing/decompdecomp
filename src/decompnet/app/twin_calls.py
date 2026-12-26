"""The saved C of a function with the matched functions inlined in it called: what twin_stores.py finds, written.

m2c writes each word of the frame and each register's value as a local, in the order the scheduler left them, so an inlined function's
statements lie among the caller's own, up to a hundred of them. What is left out is told by the target: the statements that make the copy's
stores (by where they store; the target's store and the draft's have one address), then every local only those read. The words of the frame
the copies are given become one local each, as large as the function uses it, and each copy a call of a `static inline` one of its own C.
The judge decides, as for every source of the look-alike fit (twin_fit_autopilot.py).
"""
from __future__ import annotations

import re
from collections import defaultdict

from ..forks import csource
from . import regional_adapt, twin_evidence, twin_inlined
from .twin_statements import Unwritten, places
from .twin_statements import signature as signed
from .twin_stores import KINDS

PLACED = .7      # of a copy's stores whose line in the saved C has to be known
PROPOSALS = 6    # sources offered
NAME = r'[A-Za-z_]\w*'
FLOATING = ('f32', 'float')
FIELD = rf'M2C_FIELD\(\s*(?P<amp>&\s*)?(?P<of>{NAME})\s*,\s*(?P<as>[\w ]+?)\s*\*\s*,\s*(?P<by>-?(?:0[xX][0-9a-fA-F]+|\d+))\s*\)'
SLOT = r'sp(?P<at>[0-9A-F]+)'
DECLARED = re.compile(rf'(?m)^[ \t]*(?P<kind>(?:unsigned\s+|signed\s+)?{NAME})\s+{SLOT}\s*(?:\[\s*(?P<count>\w+)\s*\])?\s*;[ \t]*\n')
STATEMENT = re.compile(r'^\s*(?P<to>[^=;{}]*[^=;{}\s!<>+\-*/&|^%])\s*=(?!=)\s*(?P<of>[^;]*);\s*$')
LOCAL = rf'(?!return\b|goto\b|extern\b|typedef\b)(?:(?:unsigned|signed|const|struct)\s+)*{NAME}[ \t*]+({NAME})\s*(?:\[\s*\w*\s*\])?'
CALLS = re.compile(rf'(?<![\w.>])(?!M2C_[A-Z]|sizeof\b)({NAME})\s*\(')


class Lines:
    """The function's lines: what each stores to, and which are left. `slots`: {a frame slot's name: (its type, whether it is an array)}."""

    def __init__(self, code, span, parameters, resolve=lambda name: None):
        self.code, self.span, self.parameters, self.resolve = code, span, parameters, resolve
        self.slots = {f'sp{m["at"]}': (m['kind'], bool(m['count'])) for m in DECLARED.finditer(code, *span)}
        self.first = code.count('\n', 0, span[0]) + 1  # (the function's; its own lines are counted from 0)
        self.lines = code[span[0]:span[1]].split('\n')
        self.locals = set(re.findall(rf'(?m)^\s*{LOCAL}\s*;', code[span[0]:span[1]]))

    def stored(self):
        """{where a statement stores, as (parameter's value or 'frame', offset): [its lines]}"""
        out = defaultdict(list)
        for n, line in enumerate(self.lines):
            m = STATEMENT.match(line)
            if m and (place := self.place(m['to'].strip())):
                out[place].append(n)
        return out

    def left(self, run, stores):
        """(the statements of a run the rest of the function still needs, for after the call, {a local set in the run: where the copy stored
        the same}): what the compiler had in a register from the inlined function, the caller reads from memory."""
        made, aliases = {}, {}
        for n in sorted(run):
            m = STATEMENT.match(self.lines[n])
            if m and n in stores:
                value = re.sub(r'^(?:\(\s*\w+\s*\)\s*)*\(?|\)?$', '', m['of'].strip())
                aliases = {name: place for name, place in aliases.items() if place != m['to'].strip()}
                if value.isidentifier():
                    aliases[value] = m['to'].strip()
            elif m and m['to'].strip().isidentifier():
                made[m['to'].strip()] = n, m['of']
        later = '\n'.join(self.lines[max(run) + 1:])
        again = set(re.findall(rf'(?m)^\s*({NAME})\s*=(?!=)', later))
        aliases = {name: place for name, place in aliases.items() if name in made and name not in again}
        todo, kept = [name for name in made if name not in aliases and re.search(rf'(?<![\w.>]){name}\b', later)], {}
        while todo:
            n, value = made[todo.pop()]
            if n not in kept and not _calling(value):
                kept[n] = self.lines[n]
                todo += [name for name in set(re.findall(NAME, value)) if name in made and name not in aliases]
        head = {n: re.match(r'(\s*[^=]*=)(.*)', line, re.S) for n, line in kept.items()}
        def read(text):
            return re.sub(rf'(?<![\w.>]){NAME}\b', lambda m: aliases.get(m[0], m[0]), text)
        return [m[1] + read(m[2]) for _, m in sorted(head.items())], aliases

    def run(self, stored, called, side, name_at):
        """The lines (from 0) from the first of a copy's to its last, whole blocks, or None when a call of the caller's own is among them."""
        there = {}
        for address in set(side.called.values()):
            of = [j for j in sorted(side.called) if side.called[j] == address]
            name = re.compile(rf'\b{re.escape(name_at(address, call=True))}\s*\(')
            at = [n for n, line in enumerate(self.lines) for _ in name.finditer(line)] if address is not None else []
            if len(at) == len(of):
                there.update(zip(of, at))
        if not called <= there.keys():
            return None
        depths = _depths(self.lines)
        low, high = min([*stored, *(there[j] for j in called)]), max([*stored, *(there[j] for j in called)])
        callees = {side.called[j] for j in called}
        for _ in range(60):
            depth = min(depths[low:high + 1])
            if depths[low] > depth:
                low -= 1
            elif depths[high] > depth or re.search(r'\{\s*$', self.lines[high]) or re.match(r'\s*(?:\}\s*)?else\b', self.lines[high + 1]):
                high += 1
            elif re.match(r'\s*\}', self.lines[low]):
                low -= 1
            else:
                break
        else:
            return None
        if low < 1 or high >= len(self.lines) - 1 or any(low <= n <= high and side.called[j] not in callees for j, n in there.items()):
            return None
        return set(range(low, high + 1))

    def place(self, text):
        """(the frame, a parameter or, for a global, None, the offset or its address) a lvalue names, or None."""
        field = re.fullmatch(FIELD, text)
        name, offset = (field['of'], int(field['by'], 0)) if field else (None, 0)
        if not field:
            element = re.fullmatch(rf'({NAME})\s*(?:\[\s*(0[xX][0-9a-fA-F]+|\d+)\s*\])?', text)
            if not element:
                return None
            name = element[1]
            kind = self.slots.get(name, (None,))[0] or self.parameters.get(name, (None, ''))[1].rstrip('* ')
            if element[2] and kind not in KINDS or not element[2] and name in self.parameters:
                return None
            offset = int(element[2] or '0', 0) * KINDS.get(kind, 0)
        if name in self.slots:
            return 'frame', int(name[2:], 16) + offset
        if name in self.parameters:
            return self.parameters[name][0], offset
        at = None if name in self.locals else self.resolve(name)
        return (None, at + offset) if at is not None else None


def _written(side, base, address):
    """An address of the target as `Lines.place` has it; `base`: how far $sp is from the frame's address."""
    if address[0] == 'frame':
        return 'frame', address[1] - base
    root, offset = side._apart(address)
    return root, offset


def replaced(lines, side, pairs, base, back):
    """{the target's store: the line that makes it} for one copy ({theirs: ours}), by where it stores or by the instruction paired with it
    (`back`), or None when too few are known."""
    there, out = lines.stored(), {}
    for j in pairs.values():
        place = _written(side, base, side.stores[j][1])
        at = [k for k, (_, address, _) in side.stores.items() if _written(side, base, address) == place]
        own = there.get(place, ())
        n = own[at.index(j)] if len(own) == len(at) else own[0] if len(own) == 1 else (back.get(j) or 0) - lines.first
        if 0 <= n < len(lines.lines) and STATEMENT.match(lines.lines[n]):
            out[j] = n
    return out if len(out) >= PLACED * len(pairs) else None


def _calling(text):
    """Whether an expression calls something. (A cast is no call of what is in front of it, and the arguments of a call are no cast.)"""
    return CALLS.search(re.sub(r'(?<![\w)\]])\(\s*(?:unsigned\s+|signed\s+)?\w+\s*\**\s*\)', '', text))


def _depths(lines):
    """[how many braces are open before each line]"""
    out, depth = [], 0
    for line in lines:
        out.append(depth - (line.lstrip()[:1] == '}'))
        depth += line.count('{') - line.count('}')
    return out


def _head(lines, wanted):
    """The first line of the statement of the innermost block all of the `wanted` lines (from 0) are in that the first of them is in."""
    depths = _depths(lines)
    low = min(depths[min(wanted):max(wanted) + 1])
    at = min(wanted)
    while depths[at] > low or re.match(r'\s*\}', lines[at]):
        at -= 1
    return at


def _unforked(text):
    """The text without an `if` whose block is empty, when its test calls nothing."""
    for m in reversed(list(re.finditer(r'(?m)^[ \t]*if\s*\(', text))):
        depth, at = 1, m.end()
        while at < len(text) and depth:
            depth += (text[at] == '(') - (text[at] == ')')
            at += 1
        empty = re.compile(r'\s*\{\s*\}(?!\s*else)[ \t]*\n').match(text, at)
        if empty and not _calling(text[m.end():at]):
            text = text[:m.start()] + text[empty.end():]
    return text


def swept(source, function, keep=()):
    """The C without the statements that only set a local nothing reads, and the blocks that leaves empty; `keep`: locals something reads
    that the C doesn't show."""
    for _ in range(8):
        span, code = csource.find(source, function), regional_adapt._code_only(source)
        if not span:
            return source
        body = code[span[0]:span[1]]
        lines, starts = body.split('\n'), [0]
        for line in lines:
            starts.append(starts[-1] + len(line) + 1)
        own = set(re.findall(rf'(?m)^[ \t]*{LOCAL}\s*;', body)) - set(re.findall(rf'&\s*({NAME})', body)) - set(keep)
        sets, needed = defaultdict(set), set()
        for k, line in enumerate(lines):
            m = STATEMENT.match(line)
            words = set(re.findall(NAME, line))
            loose = k and re.search(r'(?:\)|\belse)\s*$', lines[k - 1])  # (the body of an `if` without braces)
            declares = re.match(rf'\s*{LOCAL}\s*;\s*$', line)
            to = m and re.fullmatch(rf'\s*({NAME})\s*(?:\[\s*\w+\s*\])?', m['to'])
            if to and to[1] in own and not loose and not _calling(m['of']):
                sets[to[1]].add((k, frozenset(re.findall(NAME, m['of']))))
            elif not declares or declares[1] not in own:
                needed |= words
        todo = list(needed)
        while todo:
            for _, words in sets.get(todo.pop(), ()):
                todo += words - needed
                needed |= words
        gone = [k for name, made in sets.items() if name not in needed for k, _ in made]
        gone += [k for k, line in enumerate(lines) if (m := re.match(rf'\s*{LOCAL}\s*;\s*$', line))
                 and m[1] in own and m[1] not in needed]
        after = twin_evidence.replace(source, [(span[0] + starts[k], span[0] + starts[k + 1], '') for k in gone])
        lo, hi = csource.find(after, function)
        text = after[lo:hi]
        text = _unforked(re.sub(r'\}\s*else\s*\{\s*\}', '}', text))
        after = after[:lo] + text + after[hi:]
        if after == source:
            return source
        source = after
    return source


class Room:
    """A run of the caller's frame one of the calls is given: a local of its own. `kind`: what its elements are, or None for a mixed one."""

    def __init__(self, at, size, kind):
        self.at, self.size, self.kind = at, size, kind
        self.name = f'inlinedFrame{at:X}'

    def holds(self, at):
        return self.at <= at < self.at + self.size

    def declared(self):
        kind = self.kind or 's32'
        return f'    {kind} {self.name}[{(self.size + KINDS[kind] - 1) // KINDS[kind]}];\n'

    def place(self, at, kind):
        offset, size = at - self.at, KINDS.get(kind, 4)
        if self.kind and size == KINDS[self.kind] and not offset % size and (kind == self.kind or self.kind in FLOATING):
            return f'{self.name}[{offset // size}]'
        return f'(*({kind} *) ((char *) {self.name} + {offset:#x}))'

    def pointer(self, at, kind):
        offset = at - self.at
        if self.kind and KINDS.get(kind) == KINDS[self.kind] and not offset % KINDS[self.kind]:
            return f'(&{self.name}[{offset // KINDS[self.kind]}])' if offset else self.name
        return f'(({kind} *) ((char *) {self.name} + {offset:#x}))'


def furnished(source, function, rooms):
    """The C with the words of the frame m2c named each for itself (`sp50[17]`, `M2C_FIELD(&sp10, f32 *, 4)`) as elements of the rooms."""
    span, code = csource.find(source, function), regional_adapt._code_only(source)
    body, slots = source[span[0]:span[1]], {}
    for m in DECLARED.finditer(code, *span):
        slots[f'sp{m["at"]}'] = m['kind'], bool(m['count'])

    def room(at):
        return next((r for r in rooms if r.holds(at)), None)

    def field(m):
        at = int(m['of'][2:], 16) + int(m['by'], 0) if m['of'] in slots else None
        found = at is not None and room(at)
        return found.place(at, m['as']) if found else m[0]

    def word(m):
        name = f'sp{m["at"]}'
        if name not in slots:
            return m[0]
        (kind, array), at = slots[name], int(m['at'], 16)
        at += int(m['n'], 0) * KINDS.get(kind, 4) if m['n'] else 0
        found = room(at)
        if not found or array and m['any'] and not m['n']:
            return m[0] if not found else f'{m["amp"] or ""}{found.pointer(at, kind)}{m["any"]}'
        if m['amp']:
            return found.pointer(at, kind)
        return found.pointer(at, kind) if array and not m['n'] else found.place(at, kind)
    opening = body.index('{') + 1
    head, rest = body[:opening], body[opening:]
    rest = re.sub(FIELD, field, rest)
    rest = _words(rest, word)
    kept = ''.join(r.declared() for r in sorted(rooms, key=lambda r: r.at))
    source = source[:span[0]] + head + '\n' + kept.rstrip('\n') + rest + source[span[1]:]
    # (a slot nothing names any more)
    for name in slots:
        lo, hi = csource.find(source, function)
        if len(re.findall(rf'\b{name}\b', source[lo:hi])) == 1:
            source = source[:lo] + re.sub(rf'(?m)^[^\n;{{}}]*\b{name}\s*(?:\[[^\]]*\])?\s*;[ \t]*\n', '', source[lo:hi], count=1) + source[hi:]
    return source


def _words(text, word):
    """`word` applied to every use of a frame word, not to its declaration."""
    out, last = [], 0
    for m in re.finditer(rf'(?P<amp>&\s*)?(?<![\w.>]){SLOT}\b(?P<any>\s*\[\s*(?:(?P<n>0[xX][0-9a-fA-F]+|\d+)\s*\])?)?', text):
        line = text[text.rfind('\n', 0, m.start()) + 1:text.find('\n', m.end()) + 1]
        out += [text[last:m.start()], m[0] if DECLARED.match(line) else word(m)]
        last = m.end()
    return ''.join(out) + text[last:]


def _rooms(copies, base):
    """The runs of the frame the copies are given, none over another. `copies`: [({parameter: value}, {parameter: (its bytes, type)})]"""
    sizes = {}
    for given, reach in copies:
        for name, value in given.items():
            if value[0] == 'frame' and name in reach:
                size, kind = reach[name]
                held = sizes.get(value[1] - base, (0, kind))
                sizes[value[1] - base] = max(size, held[0]), kind if kind == held[1] else None
    starts = sorted(sizes)
    out = []
    for at, after in zip(starts, [*starts[1:], None]):
        size, kind = sizes[at]
        size = (size + 7) // 8 * 8
        out.append(Room(at, size if after is None else min(size, after - at), kind))
    return out


def whole(source, function):
    """The C with the parameters m2c left out of the list and out of the calls that pass them on: it names each by its place (`arg1` first)."""
    read = signed(source, function)
    names = [re.fullmatch(r'arg(\d)', name) for name, _ in read[2]] if read else []
    if not names or None in names or any(f64 in kind for _, kind in read[2] for f64 in ('f64', 'double', 'long long', 's64', 'u64')):
        return source
    at = [int(m[1]) for m in names]
    if at != sorted(set(at)) or at == list(range(len(at))):
        return source
    given = dict(zip(at, source[read[3][0]:read[3][1]].strip('()').split(',')))
    if len(given) != len(at):
        return source
    listed = ', '.join(given[n].strip() if n in given else f's32 arg{n}' for n in range(at[-1] + 1))
    lead, tail = ('(', ')') if source[read[3][0]] == '(' else ('', '')
    return source[:read[3][0]] + lead + listed + tail + source[read[3][1]:]


def literal(fit, found):
    """The matched C of the copies `found`, all of one function, as it is inlined: a number is one, not a global's or a local's name for it
    (each copy has its own, and none has the register the local stood for), and a block that only kept a statement apart is open."""
    copy = found[0]
    runs = [(min(c.pairs.values()), max(c.pairs.values()), None) for c in found]
    text = twin_inlined.constants(copy.donor['matched_source'], copy.theirs.flow, copy.side.flow, runs, fit.read, fit.syms, fit.big)
    span = csource.find(text, copy.name)
    body = re.sub(r'(?m)^[ \t]*do\s*\{\s*\}\s*while\s*\(\s*0\s*\)\s*;[ \t]*\n|\bdo\s*\{\s*\}\s*while\s*\(\s*0\s*\)\s*;', '', text[span[0]:span[1]])
    body = re.sub(r'\bdo\s*\{\s*((?:(?!\b(?:break|continue)\b)[^{}])*;)\s*\}\s*while\s*\(\s*0\s*\)\s*;', r'\1', body)
    for name in re.findall(rf'(?:^|(?<=[;{{]))[ \t]*{LOCAL}\s*(?=;)', regional_adapt._code_only(body), re.M):
        made = re.findall(rf'(?<![\w.>&])(?:&\s*)?{name}\s*(?:[-+*/|&^]|<<|>>)?=(?!=)[^;]*;', body)
        number = re.fullmatch(rf'{name}\s*=\s*(\(?-?(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d*)?(?:[eE][-+]?\d+)?[fF]?)\)?)\s*;', made[0]) if len(made) == 1 else None
        if number and not re.search(rf'&\s*{name}\b|\b{name}\s*(?:\+\+|--)|(?:\+\+|--)\s*{name}\b', body):
            gone = re.escape(made[0]), rf'(?:(?:unsigned|signed|const)\s+)*{NAME}[ \t]+{name}\s*;'
            for statement in gone:  # (on a line of its own, or beside others)
                body = re.sub(rf'(?m)^[ \t]*{statement}[ \t]*\n|(?<![\w.>]){statement}', '', body, count=1)
            body = re.sub(rf'(?<![\w.>]){name}\b', number[1], body)
    return text[:span[0]] + body + text[span[1]:]


def sources(fn, fit, source, found):
    """[the saved C with the copies `found` calls of one `static inline` function each]: all of them, then one function's at a time."""
    found = [copy for copy in found if not re.search(rf'\b{re.escape(copy.name)}_inline\b', source)]
    read = fit.described(whole(source, fn['name'])) if found else None
    if read is None or not read[1].signature:
        return []
    writer, side, out = read[1], found[0].side, []
    base = min((state[29][1] for state in side.flow.before if state and state.get(29, ('',))[0] == 'frame'), default=0)
    names = list(dict.fromkeys(copy.name for copy in found))
    for chosen in [names, *([[name] for name in names] if len(names) > 1 else [])]:
        some = [copy for copy in found if copy.name in chosen]
        text = _called(writer, some, base, {name: literal(fit, [copy for copy in some if copy.name == name]) for name in chosen}, fit.header, fn['name'])
        if text is None:
            continue
        out.append(text)
        for name in dict.fromkeys(copy.name for copy in some if copy.calls):
            if written := pasted(text, name, fn['name']):
                out.append(written)
    return list(dict.fromkeys(out))[:PROPOSALS]


def pasted(source, name, function):
    """The source with each call of a copy the copy's body itself, on what the call passed, and one set of its locals for all of them; or None.
    Called, each copy has locals of its own and keeps a pointer it was given in a register; a caller that wrote the statements out has neither."""
    read, code = signed(source, f'{name}_inline'), regional_adapt._code_only(source)
    span = csource.find(source, f'{name}_inline')
    if not read or not span:
        return None
    opening = code.index('{', read[3][1])
    body = source[opening + 1:code.rindex('}', opening, span[1])]
    plain = regional_adapt._code_only(body)
    own = re.match(rf'(?:\s*{LOCAL.replace("(" + NAME + ")", NAME)}\s*;)*', plain)
    names = set(re.findall(rf'(?m)^\s*{LOCAL}\s*;', plain[:own.end()]))
    lo, hi = csource.find(source, function)
    if re.search(rf'\breturn\b|(?m:^\s*{LOCAL}\s*=(?!=))', plain) or names & set(re.findall(NAME, source[lo:hi])) \
            or plain.count(';', 0, own.end()) != len(names):
        return None
    statements, calls = body[own.end():].strip('\n').rstrip(), []
    for m in re.finditer(rf'(?m)^[ \t]*{re.escape(name)}_inline(\()', source[lo:hi]):
        spans = twin_evidence._arguments(source[lo:hi], m.start(1))
        if spans is None or len(spans) != len(read[2]):
            return None
        calls.append((lo + m.start(), source.index(';', lo + spans[-1][1]) + 1 if spans else lo + m.end(), [source[lo + a:lo + b].strip() for a, b in spans]))
    for start, end, passed in reversed(calls):
        given = {parameter: value if re.fullmatch(r'\w+', value) else f'({value})' for (parameter, _), value in zip(read[2], passed)}
        for parameter in given:
            use = rf'(?<![\w.>]){parameter}\b'
            if re.search(rf'(?:{use}\s*(?:[-+*/|&^]|<<|>>)?=(?!=)|{use}\s*(?:\+\+|--)|(?:\+\+|--)\s*{use}|(?<!&)&\s*{use}\s*(?!\s*(?:->|\[)))', statements):
                return None
        text = re.sub(rf'(?<![\w.>])(?:{"|".join(given)})\b', lambda m, given=given: given[m[0]], statements) if given else statements
        source = source[:start] + text + source[end:]
    lo, hi = csource.find(source, function)
    at = source.index('{', lo) + 1
    source = source[:at] + '\n' + body[:own.end()].strip('\n') + source[at:]
    gone = csource.find(source, f'{name}_inline')
    return source[:gone[0]] + source[gone[1]:] if gone else source


def _called(writer, some, base, written, header, function):
    """The source with the lines of the copies `some` gone and a call for each, or None; `written`: {a function: its C}."""
    side, rooms = some[0].side, _rooms([(copy.given, copy.reach) for copy in some], base)
    parameters = {name: (key, kind) for key, (name, kind) in zip(places(writer.signature[2]), writer.signature[2])}
    lines = Lines(writer.code, writer.span, parameters, side.resolve)
    back = {j: writer.lines.get(i) for j, i in writer.back.items()}
    for room in rooms:
        writer.names['frame', room.at + base] = room.name
    gone, calls, kept, renamed, used = set(), defaultdict(list), {}, {}, []
    for copy in some:
        made = replaced(lines, side, copy.pairs, base, back)
        own = made and {n for j, n in made.items() if not side.shared(j)}
        if not own:
            continue
        try:
            passed = [writer.write(('address', value[1], 0) if value[0] == 'int' and value[1] >> 28 == 8 else value) for value in copy.given.values()]
        except (Unwritten, RecursionError):
            continue
        its = set(made.values())
        if copy.calls:  # (what it calls, tests and keeps is between its first call and its last store)
            own = lines.run(own, copy.calls, side, writer.name_at)
            if not own or gone & own:
                continue
            kept[_head(lines.lines, own)], aliases = lines.left(own, its)
            renamed.update({(name, max(own)): place for name, place in aliases.items()})
            its |= own
        gone |= its
        used.append(copy.name)
        calls[_head(lines.lines, own)].append((min(copy.pairs.values()), f'    {copy.name}_inline({", ".join(passed)});'))
    if not calls:
        return None
    text = []
    for n, line in enumerate(writer.source[writer.span[0]:writer.span[1]].split('\n')):
        text += [call for _, call in sorted(calls.get(n, ()))] + kept.get(n, [])
        if n not in gone:
            for (name, last), place in renamed.items():
                if n > last:
                    line = re.sub(rf'(?<![\w.>]){name}\b', lambda m, place=place: place, line)
            text.append(line)
    source = writer.source[:writer.span[0]] + '\n'.join(text) + writer.source[writer.span[1]:]
    source = swept(source, function, [name for name in lines.slots if any(room.holds(int(name[2:], 16)) for room in rooms)])
    source = furnished(source, function, rooms)
    for name in dict.fromkeys(used):
        made = twin_inlined.helper(written[name], name, set(re.findall(NAME, writer.code + header)))
        if made is None:
            return None
        copied, source = twin_inlined.once(made[0], source, function, header)
        at = (signed(source, function) or (0,))[0]
        source = source[:at] + copied + source[at:]
    return source
