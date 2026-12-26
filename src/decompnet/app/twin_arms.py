"""The arms of a `switch` for the look-alike fit (app/twin_adapt.py): the look-alike's where the target's arm is the same code, the
others written from the target.

Two message handlers of one game share their list arms and nothing else: other callees, one guard more, a `default` that returns.
Aligned as one body the wrong arms pull the right ones apart. Here the target is followed from its first instruction for each value
the `switch` can have (the tests of that value and its jump table are the only thing decided), which gives each arm's own code whatever
order the compiler laid the arms in and whichever ends they share.
"""
from __future__ import annotations

import re
from collections import Counter
from copy import copy
from difflib import SequenceMatcher

from ..arch.mips_flow import negated
from .twin_statements import LIMIT, Unwritten, likely

ALIKE = .8        # of an arm's instructions the look-alike's has too: its C is kept, and the rest of the fit goes on with it
ARMS = 40         # arms a switch may have
STEPS = 600       # instructions followed for one arm
OTHER = 0x6b43a9  # a value no case has
NUMBER = re.compile(r'\s*(-?(?:0[xX][0-9a-fA-F]+|\d+))\s*$')
EXIT = -1


def leaves(value):
    if value and value[0] == 'op':
        return [x for part in value[2:] if part for x in leaves(part)]
    return leaves(value[2]) if value and value[0] == 'cast' else [] if not value or value[0] == 'int' else [value]


def known(value, chosen, number):
    """What an expression is when `chosen` is `number`, as 32 bits, or None."""
    if value == chosen:
        return number & 0xffffffff
    if not value or value[0] == 'int':
        return value[1] & 0xffffffff if value else None
    if value[0] == 'cast':
        inner = known(value[2], chosen, number)
        bits = {'unsigned char': 8, 'unsigned short': 16, 'signed char': 8, 'short': 16}.get(value[1])
        if inner is None or bits is None:
            return inner if value[1] in ('int', 'unsigned int') else None
        inner &= (1 << bits) - 1
        return inner if value[1].startswith('unsigned') else _signed(inner, bits) & 0xffffffff
    if value[0] != 'op' or value[2] is None:
        return None
    a, b = known(value[2], chosen, number), known(value[3], chosen, number)
    if a is None or b is None:
        return None
    if value[1] in ('<', '<=', '>', '>='):
        if not any(v[0] == 'cast' and v[1] == 'unsigned int' for v in value[2:4]):
            a, b = _signed(a, 32), _signed(b, 32)
        return int({'<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[value[1]])
    made = {'+': a + b, '-': a - b, '*': a * b, '&': a & b, '|': a | b, '^': a ^ b, '==': int(a == b), '!=': int(a != b)}.get(value[1])
    return None if made is None else made & 0xffffffff


def _signed(value, bits):
    return value - (1 << bits) if value >> bits - 1 & 1 else value


class Arms:
    """`writer`: twin_statements.Writer of the look-alike's body. `read(address, size)`: the game's bytes."""

    def __init__(self, writer, read):
        self.w, self.read, self.flow = writer, read, writer.theirs
        self.words, self.goes = writer.target.words, {}
        self.chosen, self.values = self._selector()

    def _selector(self):
        """(the value a jump table is read by, else the one the target's tests ask about most; the numbers they compare it with)"""
        asked, numbers, tables, self.first = Counter(), {}, {}, {}
        for at, word in enumerate(self.words):
            if word >> 26 == 0 and word & 63 == 8 and word >> 21 & 31 != 31 and self.flow.before[at]:
                table = self.flow.before[at].get(word >> 21 & 31)
                found = {v for v in leaves(table[2]) if v[0] != 'address'} if table and table[0] == 'load' else set()
                if len(found) == 1:
                    tables.setdefault(found.pop(), at)
        for where, (condition, _) in sorted(self.flow.tests.items()):
            found = set(leaves(condition))
            if len(found) != 1 or condition[0] != 'op' or condition[3][0] != 'int':
                continue
            [leaf] = found
            if leaf in tables:  # (the range test before the table is where that switch starts: another test may ask earlier)
                if where > tables[leaf]:
                    continue
                asked[leaf], self.first[leaf], numbers[leaf] = len(self.words), where, set()
            asked[leaf] += 1
            self.first.setdefault(leaf, where)
            low = next((v[3][1] for v in _sums(condition[2]) if v[3][0] == 'int'), 0)
            at = _signed(condition[3][1] - low & 0xffffffff, 32)
            # (`x - 5 < 6u` before a jump table is six values)
            numbers.setdefault(leaf, set()).update(range(at - condition[3][1], at + 1) if 0 < condition[3][1] <= ARMS and condition[1] in ('<', '>=')
                                                   else (at - 1, at, at + 1))
        asked = Counter({leaf: n for leaf, n in asked.items() if leaf in numbers and self.flow.before[self.first[leaf]]})
        if not asked:
            return None, ()
        leaf = asked.most_common(1)[0][0]
        return leaf, sorted(numbers[leaf])

    def _step(self, at, state):
        """(what the instruction, with its slot, does: a Flow of only that; [(next, state)])"""
        path = copy(self.flow)
        path.stores, path.loads, path.calls, path.tests, path.defined, path.returns = {}, {}, {}, {}, {}, {}
        path.before = {at: state}
        return path, path._run(at)

    def _next(self, at, state, number):
        """(Flow of the step, the one way it goes when the value is `number`, or its ways)"""
        path, sides = self._step(at, state)
        word = self.words[at]
        if len(sides) == 2 and at in path.tests:
            holds = known(path.tests[at][0], self.chosen, number)
            if holds is not None:
                return path, [sides[0 if holds else 1]], True
        if word >> 26 == 0 and word & 63 == 8 and word >> 21 & 31 != 31:
            to = self._table(state.get(word >> 21 & 31), number)
            after = dict(state)
            if at + 1 < len(self.words):
                path._step(at + 1, after)
            return path, [(to, after)], True
        return path, sides, False

    def _table(self, value, number):
        if not value or value[0] != 'load' or value[2][0] not in ('op', 'address'):
            raise Unwritten
        parts, table, at = [value[2]], None, value[3]
        while parts:
            part = parts.pop()
            if part[0] == 'op' and part[1] == '+' and any(x[0] == 'address' for x in leaves(part)):
                parts += part[2:4]
            elif part[0] == 'address':
                table = part[1] + part[2] if isinstance(part[1], int) else None
            else:
                index = known(part, self.chosen, number)
                if index is None:
                    raise Unwritten
                at += _signed(index, 32)
        data = bytes(self.read(table + at, 4) or b'') if table is not None else b''
        own, to = self.flow.own, int.from_bytes(data, self.w.order)
        if len(data) != 4 or not isinstance(own, int) or not 0 <= to - own < 4 * len(self.words):
            raise Unwritten
        return (to - own) // 4

    def entry(self, number):
        """(where the arm of `number` starts, the state there): after the last decision its value makes."""
        at = self.first[self.chosen]
        state, found = self.flow.before[at], None
        for _ in range(STEPS):
            path, sides, decided = self._next(at, state, number)
            if decided:
                found = sides[0]
            if len(sides) != 1 or found and (path.calls or any(s[1][0] != 'frame' for s in path.stores.values())):
                break
            at, state = sides[0]
        if found is None:
            raise Unwritten
        return found

    def _graph(self, start, state, number, stop):
        """{instruction: where it goes} from `start` to `stop` or the return."""
        graph, todo = {}, [(start, state)]
        while todo:
            at, state = todo.pop()
            if at in graph or at == stop:
                continue
            if len(graph) > STEPS or not 0 <= at < len(self.words):
                raise Unwritten
            path, sides, _ = self._next(at, state, number)
            graph[at] = [to for to, _ in sides] or [EXIT]
            todo += sides
        return graph

    def _joins(self, graph, stop):
        """{test: the first instruction every way on from it reaches}"""
        after = {at: None for at in graph}
        ends = {EXIT: {EXIT}, stop: {stop}}
        moved = True
        while moved:
            moved = False
            for at in sorted(graph, reverse=True):
                ways = [ends.get(to) or after.get(to) for to in graph[at]]
                ways = [w for w in ways if w is not None]
                new = {at} | set.intersection(*ways) if ways else None
                if new != after[at]:
                    after[at], moved = new, True
        out = {}
        for at, ways in graph.items():
            if len(ways) == 2:
                common = (after[at] or set()) - {at}
                size = {n: len((after.get(n) or ends.get(n) or ())) for n in common}
                out[at] = max(common, key=size.get) if common else EXIT
        return out

    def draft(self, number, start, state, stop):
        """(the arm's statements, the state where it leaves the switch or None when it returns)"""
        self.joins = self._joins(self._graph(start, state, number, stop), stop)
        self.stop, self.number, self.steps, keep, names = stop, number, 0, self.w.theirs, dict(self.w.names)
        try:
            lines, end = self._run(start, state, stop)
        finally:
            self.w.theirs, self.w.names = keep, names
        used = [n for n in self.results if any(re.search(rf'\b{n}\b', line.partition(f'{n} = ')[2] or line) for line in lines if not line.startswith(f'{n} = ')
                                               or line.count(n) > 1)]
        for name in self.results:
            if name not in used:
                lines = [line.replace(f'{name} = ', '', 1) for line in lines]
        if used:
            lines = ['{', *(f'int {name};' for name in used), *lines, '}']
        return lines, end

    def left(self, stop):
        """Whether what an arm leaves in the result's register is what the function returns: nothing after the switch sets it."""
        at, state, mark = stop, {**self.flow.before[0], 2: ('int', OTHER)}, ('int', OTHER)
        for _ in range(48):
            path, sides, _ = self._next(at, state, OTHER)
            if path.returns:
                return path.returns[at][0] == mark
            if len(sides) != 1:
                return False
            at, state = sides[0]
        return False

    results = ()

    def _run(self, at, state, until):
        """(statements from `at` to `until`, the state there or None when every way returned)"""
        lines = []
        while at != until:
            self.steps += 1
            if at in (EXIT, self.stop) or self.steps > STEPS:
                raise Unwritten
            path, sides, decided = self._next(at, state, self.number)
            self.w.theirs = path
            slot = at in path.tests and likely(self.words[at])
            for j in sorted(path.stores):
                if path.stores[j][1][0] != 'frame' and not slot:
                    lines.append(self.w._statement(j))
            if at in path.calls:
                name = f'got{len(self.results)}'
                text = self.w._statement(at)
                self.results = [*self.results, name]
                self.w.names[('call', at, False)] = name
                lines.append(f'{name} = {text}')
            if at in path.returns:
                value = path.returns[at][0]
                void = self.w.signature and re.search(r'\bvoid\s*$', self.w.signature[1])
                lines.append('return;' if void else f'return {self.w.write(value)};')
                return lines, None
            if not sides:
                raise Unwritten
            if len(sides) == 1:
                at, state = sides[0]
                continue
            condition, join = path.tests[at][0], self.joins[at]
            goal = until if join == EXIT else join
            test, no = self.w.write(condition), self.w.write(negated(condition))
            taken = [self.w._statement(j) for j in sorted(path.stores) if path.stores[j][1][0] != 'frame'] if slot else []
            more, one = self._run(*sides[0], goal)
            other, two = self._run(*sides[1], goal)
            taken += more
            if other:
                lines += [f'if ({no}) {{', *other, *(['} else {', *taken] if taken else []), '}']
            elif taken:
                lines += [f'if ({test}) {{', *taken, '}']
            if one is None and two is None:
                return lines, None
            state = one if two is None else two if one is None else {k: v for k, v in one.items() if two.get(k) == v}
            at = goal
        return lines, state


def _sums(value):
    if value and value[0] == 'cast':
        yield from _sums(value[2])
    elif value and value[0] == 'op' and value[1] == '+':
        yield value


def switches(code, lo, hi):
    """[(start of the body, its end, [(labels, start of the labels, start of the statements, end)])] of the C's switches with numbers for cases."""
    out = []
    for m in re.finditer(r'\bswitch\s*\(', code[lo:hi]):
        at = code.find('{', lo + m.end())
        depth, groups, i = 0, [], at
        while at > 0 and i < hi:
            c = code[i]
            depth += (c == '{') - (c == '}')
            if depth == 0:
                break
            label = depth == 1 and re.compile(r'(?:\bcase\b([^:?]*)|\bdefault\s*):').match(code, i) if c in 'cd' and not code[i - 1].isalnum() else None
            if label:
                number = NUMBER.match(label[1]) if label[1] else None
                if label[1] and not number:
                    groups = None
                    break
                value = int(number[1], 0) if number else None
                if groups and not code[groups[-1][2]:i].strip():
                    groups[-1][0].append(value)
                    groups[-1][2] = label.end()
                else:
                    if groups:
                        groups[-1][3] = i
                    groups.append([[value], i, label.end(), 0])
                i = label.end()
                continue
            i += 1
        if groups:
            groups[-1][3] = i
            out.append((at + 1, i, groups))
    return out


def sources(writer, read, order):
    """The C with the arms that are other code in the target written from it: all of them, then each alone."""
    try:
        return _sources(writer, read, order)
    except Unwritten:
        return []


def _sources(writer, read, order):
    lo, hi = writer.span
    found = switches(writer.code, lo, hi)
    if len(found) != 1:
        return []
    [(first, end, groups)] = found
    writer.order = order
    arms = Arms(writer, read)
    if arms.chosen is None:
        return []
    line_of = lambda at: writer.code.count('\n', 0, at) + 1  # noqa: E731
    ours = [_kind(writer.body.words[i]) for i in range(len(writer.body.words))]
    last = line_of(end)
    after = sorted(writer.body.pairs[i] for i, n in writer.lines.items() if n > last and i in writer.body.pairs)
    labels = {v for group in groups for v in group[0] if v is not None}
    entries = {}
    beyond = arms.entry(OTHER)
    for number in sorted({*labels, *(v for v in arms.values if -1 <= v)}):
        start, state = arms.entry(number)
        if start != beyond[0]:
            entries.setdefault(start, (state, []))[1].append(number)
    if not entries or len(entries) > ARMS:
        return []
    reach = [set(arms._graph(start, state, numbers[0], None)) for start, (state, numbers) in entries.items()]
    common = set.intersection(*reach)
    stop = next((j for j in after if j in common), None)
    if stop is None:
        return []
    returned = re.match(r'[\s}]*return\s+(\w+)\s*;', writer.code[end:])
    usual = int(returned[1], 0) if returned and NUMBER.match(returned[1]) and arms.left(stop) else None

    def ending(state):
        """How a drafted arm ends: out of the switch, or with a result of its own (`default: return 1;`)."""
        if state is None:
            return []
        value = state.get(2)
        return ['break;'] if usual is None or not value or value[0] != 'int' or value[1] == usual & 0xffffffff else [f'return {writer.write(value)};']

    def draft(number, start, state):
        arms.results = ()
        writer.members, writer.declared = {}, {}
        lines, final = arms.draft(number, start, state, stop)
        return lines + ending(final)
    try:
        otherwise = draft(OTHER, *beyond)
    except (Unwritten, RecursionError, KeyError):
        otherwise = None
    texts, drafted = [], []
    # GCC and IDO lay the arms out in the order the C has them; a short `default` is among the tests.
    for start, (state, numbers) in sorted([*entries.items(), (beyond[0], (beyond[1], [None]))], key=lambda arm: (arm[0] == stop, arm[0])):
        same = next((g for g in groups if set(g[0]) - {None} == set(numbers) - {None} and (numbers != [None] or None in g[0])), None)
        head = ''.join(f'case {n:#x}:\n' if n is not None and n > 9 else f'case {n}:\n' if n is not None else 'default:\n' for n in numbers)
        if numbers == [None] and same is None and start == stop and ending(state) == ['break;']:
            continue
        old = writer.source[same[2]:same[3]] if same else None
        if same:
            span = range(line_of(same[2]), line_of(same[3] - 1) + 1)
            mine = [ours[i] for i in sorted(writer.lines) if writer.lines[i] in span and ours[i]]
            try:
                there = [op for j in sorted(arms._graph(start, state, numbers[0] if numbers[0] is not None else OTHER, stop))
                         if (op := _kind(writer.target.words[j]))]
            except Unwritten:
                there = mine
            if SequenceMatcher(None, mine, there, False).ratio() >= ALIKE:
                texts.append((head, old, None))
                continue
        try:
            lines = draft(numbers[0] if numbers[0] is not None else OTHER, start, state)
        except (Unwritten, RecursionError, KeyError):
            if old is None:
                return []  # (a case that can't be written can't be left out either)
            texts.append((head, old, None))
            continue
        if lines == ['break;'] and (same is None or numbers == [None]) or numbers != [None] and lines == otherwise and not (labels & set(numbers)):
            continue  # (the values between two cases reach the `default` by other tests)
        drafted.append(len(texts))
        texts.append((head, old, ('\n' + '\n'.join(lines) + '\n', writer.members, writer.declared)))
    if not drafted:
        return []
    if texts[0][0] == 'default:\n':
        texts.append(texts.pop(0))
        drafted = [k - 1 if k else len(texts) - 1 for k in drafted]
    out = []
    for chosen in [drafted, *([[k] for k in drafted] if len(drafted) > 1 else [])][:LIMIT]:
        members, declared, body = {}, {}, ''
        for k, (head, old, new) in enumerate(texts):
            if k in chosen or old is None:
                if k in chosen or new and old is None:
                    body += head + new[0]
                    for at, some in new[1].items():
                        members.setdefault(at, set()).update(some)
                    declared.update(new[2])
            else:
                body += head + old
        writer.members, writer.declared = members, declared
        source = writer.made([(first, end, '\n' + body)])
        if source not in out:
            out.append(source)
    return out


def _kind(word):
    """An instruction without its registers and numbers; None for a `nop`."""
    op = word >> 26
    return None if word == 0 else (op, word & 63) if op == 0 else (op, word >> 16 & 31) if op == 1 else \
        (op, word >> 21 & 31, word & 63) if op == 17 else (op,)
