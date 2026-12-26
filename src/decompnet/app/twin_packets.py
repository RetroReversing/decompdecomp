"""The commands of an N64 display list in a function's saved C, written again from the words the target stores.

A display list is built through a pointer stepped by eight bytes, two words a command. A draft keeps the pointers of many commands in locals
and gets words onto the wrong command, or misses one, and then no rewrite of the C alone reaches the SDK's macros: the words have to be read
from the target. Here each run of commands is read from the stores that go through one pointer (arch/mips_flow.py), in the order of their
addresses, and the lines of the saved C that wrote such a run become one block a command, `{ Gfx *g = cursor++; g->w0 = A; g->w1 = B; }`,
the form the repair library's `block_packets_as_gbi_macros` folds into macros. A command whose words were right keeps its text.
"""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher
from importlib import import_module

from . import regional_adapt, twin_evidence
from .twin_inlined import unread
from .twin_statements import Unwritten, _arguments, shape

COMMANDS = {1, 3, 4, 6, *range(0xb1, 0xc1), *range(0xe4, 0x100), 0xd7, 0xd9, 0xda, 0xdb, 0xdc, 0xde, 0xdf, 0xe1, 0xe2, 0xe3}
SHORTEST = 2  # commands of a run
STARTS = 12
NEAR, NEARS, ARGUMENTS = 64, 10, 40  # the furthest an argument moves, how many are tried, the sources they make
APART = 4  # commands two differing stretches agree on between them, for them to be one
NAME = r'[A-Za-z_]\w*'


def _number(value):
    """The number a command word has in it: itself, or what is or-ed into its fields."""
    if value and value[0] == 'int':
        return value[1]
    if value and value[0] == 'op' and value[1] in '|+':
        return next((n for n in map(_number, value[2:4]) if n is not None and n >> 24 in COMMANDS), None)
    return None


def _blocks(words):
    """For each instruction the straight piece of code it is in, a branch's delay slot with the branch."""
    starts = set()
    for i, word in enumerate(words):
        op = word >> 26
        if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or op == 17 and word >> 21 & 31 == 8:
            starts |= {i + 2, i + 1 + ((word & 0xffff) ^ 0x8000) - 0x8000}
        elif op == 2 or op == 0 and word & 63 == 8:
            starts.add(i + 2)
    out, piece = [], 0
    for i in range(len(words)):
        piece += i in starts
        out.append(piece)
    return out


def _commands(flow, words):
    """[[(offset, (word 0, word 1), (its store, the other's))]] of what may be commands, one list a pointer and straight piece of code."""
    held, piece = {}, _blocks(words)
    for i, ((size, real), base, offset, value) in sorted(flow.stores.items()):
        if size != 4 or real or base is None or base[0] == 'frame':
            continue
        where = held.setdefault((base, piece[i]), [{}])
        if offset in where[-1]:  # (written twice: another list, or the same pointer on another way)
            where.append({})
        where[-1][offset] = value, i
    out = []
    for (base, _), groups in held.items():
        for given in groups:
            run = [(at, (given[at][0], given[at + 4][0]), (given[at][1], given[at + 4][1])) for at in sorted(given)
                   if at + 4 in given and (_number(given[at][0]) or 0) >> 24 in COMMANDS]
            # A second word can look like a command: 0xFFFCF279.
            phase = Counter(r[0] % 8 for r in run).most_common(1)
            out.append((base, [r for r in run if r[0] % 8 == phase[0][0]]))
    return out


def runs(flow, words):
    """_commands() that lie side by side, as one list's do and a pointer's other members do not, in the order of the code."""
    out = []
    for _, run in _commands(flow, words):
        run = [r for k, r in enumerate(run) if k and run[k - 1][0] == r[0] - 8 or k + 1 < len(run) and run[k + 1][0] == r[0] + 8]
        if len(run) >= SHORTEST:
            out.append(run)
    return sorted(out, key=lambda run: min(min(r[2]) for r in run))


def _in_order(ours, theirs):
    """paired() for lists of another length: aligned in their order by the commands' first bytes, None where too few are the same."""
    def like(a, b):
        a, b = ([(_number(r[1][0]) or 0) >> 24 for r in run] for run in (a, b))
        return 2 * SequenceMatcher(None, a, b, autojunk=False).ratio() - 1
    best = {(i, j): (0, None) for i in range(len(ours) + 1) for j in range(len(theirs) + 1) if not i or not j}
    for i, mine in enumerate(ours, 1):
        for j, run in enumerate(theirs, 1):
            best[i, j] = max((best[i - 1, j - 1][0] + like(mine, run), 2), (best[i - 1, j][0], 1), (best[i, j - 1][0], 0))
    i, j, out = len(ours), len(theirs), []
    while i and j:
        step = best[i, j][1]
        if step == 2:
            out.append((ours[i - 1], theirs[j - 1]))
        i, j = i - (step >= 1), j - (step != 1)
    return out[::-1]


def paired(ours, theirs):
    """[(a run of the saved C's code, the target's)] that are one another."""
    if len(ours) == len(theirs):
        return list(zip(ours, theirs))
    return _in_order(ours, theirs)


WIDTHS = {'u32': 4, 's32': 4, 'int': 4, 'unsigned int': 4, 'long': 4, 'unsigned long': 4, 'f32': 4, 'u8': 1, 'char': 1, 's8': 1, 'unsigned char': 1, 'void': 1,
          'u16': 2, 's16': 2, 'u64': 8, 's64': 8, 'long long': 8, 'M2C_UNK': 4}
MACRO = re.compile(rf'\s*g[A-Z]\w*\(\s*({NAME}|\(\s*\*\s*\([^()]*\)\s*&\s*{NAME}\s*\))\s*\+\+\s*(?:,.*)?\)\s*;\s*')
CAST = rf'\(\s*(?:(?:struct|unsigned|signed)\s+)?{NAME}\s*\*+\s*\)'


def element(code, types, pointer):
    """(the type a local points to, its size: 8 for a command's struct), or None."""
    m = re.search(rf'(?:^|[;{{(,])\s*(?:extern\s+)?((?:struct\s+|unsigned\s+)?{NAME})\s*(?:\**\s*{NAME}\s*,\s*)*(\*+)\s*(?:volatile\s+)?{pointer}\b', code, re.M)
    if not m:
        return None
    if m[2] != '*':
        return m[1], 4
    return m[1], WIDTHS.get(m[1]) or (8 if re.search(rf'\bw0\b[^{{}}]*(?:\}}[^{{}};]*;[^{{}}]*)?\}}\s*{re.escape(m[1])}\s*;', types) else 0)


class Lines:
    """The saved C's lines of one run: which write its commands, which only move its pointers, by following the pointers' text."""

    def __init__(self, writer, run):
        self.writer, self.code = writer, writer.code.split('\n')
        self.first, self.last, self.cursor, self.words, self.moves, self.ends = 0, -1, None, {}, set(), {}
        body, types = writer.code[writer.span[0]:writer.span[1]], writer.code + '\n' + writer.header
        near = [(n, m[1]) for _, _, pair in run for i in pair if (n := writer.lines.get(i)) and (m := self._store(n))]
        if not near:
            return
        names = {name for _, name in near}
        # A global is one of the pointers only where the game steps it with every command, not where a local takes its place.
        stepped = Counter(m[0] for n in range(len(self.code)) if (m := self._move(n)))
        low = writer.code.count('\n', 0, writer.code.index('{', writer.span[0])) + 1
        high = writer.code.count('\n', 0, writer.span[1])
        for _ in range(40):  # (every pointer made from one of them)
            more = {name for n in range(low + 1, high) if (m := self._move(n)) and (m[0] in names or m[1] in names) for name in m[:2]
                    if name in names or stepped[name] > 1 or element(body, '', name)}
            if more <= names:
                break
            names |= more
        self.sizes = {name: element(body, types, name) or element(types, types, name) for name in names}
        if any(kind is None or not kind[1] for kind in self.sizes.values()):
            return

        def mine(n):
            return low < n < high and ((m := self._store(n)) and m[1] in names or (m := self._move(n)) and m[0] in names and m[1] in names)
        ours = sorted(n for n, _ in near)
        first = last = ours[len(ours) // 2]
        while mine(first - 1) or self._plain(first - 1) and any(mine(n) for n in range(first - 6, first - 1)):
            first -= 1
        while mine(last + 1) or self._plain(last + 1) and any(mine(n) for n in range(last + 2, last + 7)):
            last += 1
        at, made = {}, set()
        for n in range(first, last + 1):
            move, store = self._move(n), self._store(n)
            if move and move[0] in names and move[1] in names:
                name, source, before, after = move
                if source not in at:
                    if at:
                        return
                    at[source], self.cursor = 0, source
                start = at[source]
                at[name] = start + before * self.sizes[source][1]
                if after:
                    at[source] = start + after * self.sizes[source][1]
                made.add(name)
                self.moves.add(n)
            elif store and store[1] in names:
                if store[1] not in at:
                    if at:
                        return
                    at[store[1]], self.cursor = 0, store[1]
                offset = self._offset(store)
                if offset is None:
                    return
                self.words[at[store[1]] + offset] = n, store['value']
                if store['step']:
                    at[store[1]] += self.sizes[store[1]][1]
        self.first, self.last, self.names, self.ends = first, last, names, at
        own = [name for name in names if not element(body, '', name)]
        self.alias = None
        if len(own) == 1 and self.cursor != own[0] or len(own) > 1:  # a global stepped with every command is the pointer the macros had
            if len(own) == 1 and own[0] in at and at.get(self.cursor) == 0 and self._move(first - 1) == (self.cursor, own[0], 0, 0):
                self.cursor = own[0]
            else:
                self.cursor = None
        elif own and (opening := self._move(first)) and opening[1:] == (own[0], 0, 0):
            self.alias = opening[0]

    def _plain(self, n):
        """A line between commands that may stay: nothing in it leaves or repeats."""
        if not 1 <= n <= len(self.code):
            return False
        line = self.code[n - 1]
        return not line.strip() or bool(re.search(r';\s*$', line)) and not re.search(r'[{}]|\b(?:if|else|for|while|do|goto|case|return|switch)\b|:\s*$', line)

    def _store(self, n):
        """A line that gives one word through a pointer: [1] the pointer, `step`, `value` and what says the offset."""
        line = self.code[n - 1] if 1 <= n <= len(self.code) else ''
        rest = r'\s*\)*\s*=(?!=)\s*(?P<value>.*);\s*'
        return re.fullmatch(rf'\s*M2C_FIELD\(\s*({NAME})\s*,\s*[^,()]*\*\s*,\s*(?P<bytes>\w+)\s*\)(?P<step>)' + rest, line) \
            or re.fullmatch(rf'[\s(]*(?:{CAST}\s*)?({NAME})\s*\)?\s*(?P<step>)(?:->\s*(?P<member>[\w.]+)|\[\s*(?P<index>\w+)\s*\])' + rest, line) \
            or re.fullmatch(rf'\s*\*\s*(?:{CAST})?\s*\(\s*(?:{CAST})\s*({NAME})\s*(?P<step>)(?:\+\s*(?P<bytes>\w+))?\s*\)' + rest, line) \
            or re.fullmatch(rf'\s*\*\s*({NAME})\s*(?P<step>(?:\+\+)?)' + rest, line)

    def _offset(self, store):
        said = store.groupdict()
        try:
            if said.get('bytes'):
                return int(said['bytes'], 0)
            if said.get('index'):
                return int(said['index'], 0) * self.sizes[store[1]][1]
        except ValueError:
            return None
        member = (said.get('member') or 'w0').split('.')[-1]
        if member in ('w0', 'w1'):
            return 4 * int(member[1])
        m = re.fullmatch(r'm([0-9A-Fa-f]+)', member)
        return int(m[1], 16) if m else None

    def _move(self, n):
        """(pointer, what it is made from, elements on from it, elements the source itself steps) when that is all a line does."""
        line = self.code[n - 1] if 1 <= n <= len(self.code) else ''
        m = re.fullmatch(rf'\s*({NAME})\s*=\s*(?:{CAST}\s*)?\(?\s*(?:{CAST}\s*)?({NAME})\s*(\+\+|\+\s*(?:0x[0-9a-fA-F]+|\d+))?\s*\)?\s*;\s*', line)
        if m:
            return m[1], m[2], 0 if m[3] in (None, '++') else int(m[3][1:].strip(), 0), 1 if m[3] == '++' else 0
        m = re.fullmatch(rf'\s*({NAME})\s*\+=\s*(0x[0-9a-fA-F]+|\d+)\s*;\s*', line)
        if m:
            return m[1], m[1], int(m[2], 0), 0
        m = re.fullmatch(rf'\s*({NAME})\s*\+\+\s*;\s*|\s*\+\+\s*({NAME})\s*;\s*', line)
        return (m[1] or m[2], m[1] or m[2], 1, 0) if m else None


def rewritten(writer, mine, target):
    """The edits that write one run from the target's words, or None: (its lines, [(start, end, text)], what to declare)."""
    lines = Lines(writer, mine)
    if lines.cursor is None or lines.last < 0 or not lines.words:
        return None
    kind, size = lines.sizes[lines.cursor]
    code, declare = regional_adapt._code_only(writer.source) + writer.header, ''
    if size == 8 and re.search(rf'\bw0\b[^{{}}]*(?:\}}[^{{}};]*;[^{{}}]*)?\}}\s*{re.escape(kind)}\s*;', code):
        packet, moved, after = kind, f'{lines.cursor}++', ''
        members = ('words.w0', 'words.w1') if re.search(rf'\}}\s*words\s*;[^{{}}]*\}}\s*{re.escape(kind)}\s*;', code) else ('w0', 'w1')
    else:
        packet, moved, after, members = 'ListCommand', f'(ListCommand *) {lines.cursor}', f' {lines.cursor} += {8 // size};', ('w0', 'w1')
        declare = 'typedef struct { unsigned int w0; unsigned int w1; } ListCommand;\n'
    start, low = min(lines.words), target[0][0]
    own = {r[0] - mine[0][0]: r[1] for r in mine}
    # Words the saved C gives in the same place keep their text, then words it gives anywhere in the run.
    texts = {at - start: text for at, (_, text) in lines.words.items()}
    blocks = []
    for at, words, _ in target:
        said = []
        for w, value in enumerate(words):
            here = own.get(at - low)
            text = texts.get(at - low + 4 * w) if here and shape(here[w]) == shape(value) else None
            if text is None:
                text = next((texts.get(k + 4 * x) for k, pair in own.items() for x in (0, 1) if shape(pair[x]) == shape(value)), None)
            if text is None or any(re.search(rf'\b{re.escape(name)}\b', text) for name in lines.names):
                try:
                    text = writer.write(value)
                except Unwritten:  # (the draft's own word there, when it is one it wrote from names of its own)
                    text = texts.get(at - low + 4 * w) if len(mine) == len(target) else None
                    if text is None or any(re.search(rf'\b{re.escape(name)}\b', text) for name in lines.names):
                        raise
            text = text.strip()
            plain = re.fullmatch(r'0x[0-9a-fA-F]+U?|\d+U?', text) or re.match(r'\(\s*(?:u32|unsigned(?:\s+int)?)\s*\)\s*[\w(&]', text)
            said.append(text if plain else f'(unsigned int) ({text})')
        blocks.append(f'{{ {packet} *_g = {moved}; _g->{members[0]} = {said[0]}; _g->{members[1]} = {said[1]};{after} }}')
    raw, out, done = writer.source.split('\n'), [], 0
    stores = {n for n, _ in lines.words.values()}
    if lines.first in lines.moves and lines._move(lines.first)[0] == lines.cursor:
        return None
    if lines.alias and lines.ends[lines.alias] == 0:  # (a local that keeps where the list began)
        if re.search(rf'\b{re.escape(lines.alias)}\b', writer.code[writer.starts[lines.last]:writer.span[1]]):
            out.append(raw[lines.first - 1].strip())
        lines.ends.pop(lines.alias)
    for n in range(lines.first, lines.last + 1):
        line = lines.code[n - 1]
        if n in stores or n in lines.moves or not line.strip():
            continue
        if any(re.search(rf'\b{re.escape(name)}\b', line) for name in lines.names):
            return None  # (something else reads the pointers on the way)
        if not re.fullmatch(rf'\s*{NAME}\s*=(?!=)[^;]*;\s*', line):  # what a call or another store waits for is written before it
            before = sum(k < n for k in stores) // 2
            out += blocks[done:max(done, before)]
            done = max(done, before)
        out.append(raw[n - 1].strip())
    out += blocks[done:]
    lead = re.match(r'[ \t]*', raw[lines.first - 1])[0]
    edits = [(writer.starts[lines.first - 1], writer.starts[lines.last], ''.join(f'{lead}{text}\n' for text in out))]
    # Afterwards the cursor stands behind the last command; the other pointers are said from it.
    end, follows = start + 8 * len(target), writer.code[writer.starts[lines.last]:writer.span[1]]
    short = 8 * (len(target) - len(mine))
    for name, at in lines.ends.items():
        behind = at + (short if at >= start + 8 * len(mine) else 0) - end
        used = [m for m in re.finditer(rf'(?<![\w.>])(?:({CAST})\s*)?{re.escape(name)}\b(\s*\+\s*(?:0x[0-9a-fA-F]+|\d+)\b)?(\s*=(?!=))?', follows)]
        if name == lines.cursor and behind == 0 or not element(writer.code[writer.span[0]:writer.span[1]], '', name) and name != lines.cursor:
            continue
        used = used[:next((k for k, m in enumerate(used) if m[3]), len(used))]  # (set again: another list's)
        for m in used:
            on = behind + (int(m[2].strip()[1:].strip(), 0) * lines.sizes[name][1] if m[2] else 0)
            text = lines.cursor if on % size == 0 and not on else f'({lines.cursor} {"+" if on > 0 else "-"} {abs(on) // size})'
            if lines.sizes[name] != lines.sizes[lines.cursor] or m[1]:
                text = f'({m[1] or "(" + lines.sizes[name][0] + " *)"} {text})'
            edits.append((writer.starts[lines.last] + m.start(), writer.starts[lines.last] + m.end(), text))
    return (lines.first, lines.last), edits, declare


def _written(writer, words, cursor, packet, members):
    """One command as a block through a cursor the C steps itself."""
    said = [writer.write(value) for value in words]
    said = [text if re.fullmatch(r'0x[0-9a-fA-F]+U?|\d+U?', text) else f'(unsigned int) ({text})' for text in said]
    return f'{{ {packet} *_g = {cursor}++; _g->{members[0]} = {said[0]}; _g->{members[1]} = {said[1]}; }}'


def _typed(writer, cursor):
    """(the cursor's text, the command's type, its two words' members) for a cursor to such a type, else None."""
    both = regional_adapt._code_only(writer.source) + writer.header
    kind = re.search(rf'\(\s*({NAME})\s*\*\s*\*\s*\)', cursor)
    kind = kind[1] if kind else (element(writer.code[writer.span[0]:writer.span[1]], both, cursor) or element(both, both, cursor) or (None,))[0]
    if not kind or not re.search(rf'\bw0\b[^{{}}]*(?:\}}[^{{}};]*;[^{{}}]*)?\}}\s*{re.escape(kind)}\s*;', both):
        return None
    words = re.search(rf'\}}\s*words\s*;[^{{}}]*\}}\s*{re.escape(kind)}\s*;', both)
    return cursor, kind, ('words.w0', 'words.w1') if words else ('w0', 'w1')


def statements(writer):
    """{a store of the target's: writes the command it is part of, or None for one another store's statement covers}, where the C steps one
    cursor with every command: a run of the target's it lacks is then inserted as commands, with the guards around it."""
    found = Counter(m[1].strip() for line in writer.code[writer.span[0]:writer.span[1]].split('\n') if (m := MACRO.fullmatch(line))).most_common(1)
    typed = _typed(writer, found[0][0]) if found and found[0][1] >= SHORTEST else None
    if typed is None:
        return {}
    out, through = {}, {}
    for base, run in _commands(writer.theirs, writer.target.words):
        for _, words, pair in run:
            out[min(pair)] = None
            out[max(pair)] = lambda words=words: _written(writer, words, *typed)
            through[base] = through.get(base, 0) + 1
    # A cursor in memory: its own steps are part of the commands, by whichever value it was last known.
    for j, (_, to, at, value) in writer.theirs.stores.items():
        if to[0] == 'address' and value and value[:2] == ('op', '+') and value[2] in through and value[3][0] == 'int' and value[3][1] % 8 == 0:
            out[j] = None
    return out


def _in_line(flow, words):
    """Every command of a body in the order of its stores: [(what it is told by, its stores)]."""
    out = []
    for _, run in _commands(flow, words):
        for _, (first, second), pair in run:
            top = _number(first) or 0
            out.append(((top if first[0] == 'int' else top >> 24, second[1] if second[0] == 'int' else None), pair, (first, second)))
    return sorted(out, key=lambda one: min(one[1]))


def stretches(writer):
    """[edit] that write a whole stretch of commands again with the guards around them, where the C and the target set other modes before the
    same drawing: from the last command they agree on to the next one."""
    ours, theirs = _in_line(writer.ours, writer.body.words), _in_line(writer.theirs, writer.target.words)
    found = []
    for tag, i0, i1, j0, j1 in SequenceMatcher(None, [c[0] for c in ours], [c[0] for c in theirs], autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if found and i0 - found[-1][1] < APART and j0 - found[-1][3] < APART:
            found[-1] = found[-1][0], i1, found[-1][2], j1
        else:
            found.append((i0, i1, j0, j1))
    out = []
    for i0, i1, j0, j1 in found:
        lines = [writer.lines.get(i) for _, pair, _ in ours[i0:i1] for i in pair]
        if not lines or None in lines or not 0 < j0 < j1 < len(theirs):
            continue
        first, last = _enclosing(writer, min(lines), max(lines))
        if first is None:
            continue
        # From the store of the command before: the branch over the first guard may stand between its two.
        lo, hi = min(theirs[j0 - 1][1]), min(theirs[j1][1])
        writer.members, writer.declared = {}, {}
        every = writer.packets
        writer.packets = {**every, **{j: None for _, pair, _ in theirs[:j0] + theirs[j1:] for j in pair}}  # (the C keeps those)
        try:
            (_, _, text), *rest = writer._block(lo, hi, first)
        except (Unwritten, RecursionError):
            continue
        finally:
            writer.packets = every
        if not rest:
            out.append((writer.starts[first - 1], writer.starts[last], text))
    return out


def _numbers(value):
    """Every number in a value, a sum's own sign with it."""
    if not isinstance(value, tuple):
        return set()
    if value and value[0] == 'int':
        return {(value[1] ^ 0x80000000) - 0x80000000}
    return set().union(*map(_numbers, value))


def arguments(writer):
    """[source] with other arguments in the macros whose words the target has otherwise: a number whose field of the word is another one, a
    coordinate some more or less (`(x + 1) << 2`), alone and in pairs, in every such macro of the same name at once."""
    ours, theirs = _in_line(writer.ours, writer.body.words), _in_line(writer.theirs, writer.target.words)
    told = [[(c[0][0] >> 24 if c[0][0] > 0xff else c[0][0]) for c in side] for side in (ours, theirs)]
    text, exact, near = writer.code.split('\n'), [], {}
    for i, j, size in SequenceMatcher(None, *told, autojunk=False).get_matching_blocks():
        for (_, pair, mine), (_, _, target) in zip(ours[i:i + size], theirs[j:j + size]):
            n = writer.lines.get(pair[0])
            if n is None or not (m := MACRO.fullmatch(text[n - 1])):
                continue
            opening = text[n - 1].index('(')
            given = _arguments(text[n - 1], opening) or []
            for a, b in zip(mine, target):
                if shape(a) == shape(b):
                    continue
                for k, (lo, hi) in enumerate(given[1:], 1):
                    arg, at = text[n - 1][lo:hi].strip(), writer.starts[n - 1]
                    lo += len(text[n - 1][lo:hi]) - len(text[n - 1][lo:hi].lstrip())
                    span = at + lo, at + lo + len(arg)
                    if re.fullmatch(r'0x[0-9a-fA-F]+|\d+', arg):
                        if a[0] == b[0] == 'int' and (new := _field(int(arg, 0), a[1], b[1])) is not None:
                            exact.append((*span, str(new)))
                        continue
                    by = re.fullmatch(r'(.*\S)\s*<<\s*(\d+)', arg)
                    shift = int(by[2]) if by else 0
                    more = {c >> shift for c in _numbers(b) - _numbers(a) if c % (1 << shift) == 0 and 0 < abs(c >> shift) <= NEAR}
                    for c in more | {1}:
                        near.setdefault((m[0].split('(')[0].strip(), k, c), set()).add((*span, _more(by[1] if by else arg, c) + (f' << {shift}' if by else '')))
    groups = [sorted(set(edits)) for edits in near.values()][:NEARS]
    ways = ([sorted(set(exact))] if exact else []) + [[edit] for edit in dict.fromkeys([*exact, *_beside(writer, text)])] + groups \
        + [sorted({*a, *b}) for x, a in enumerate(groups) for b in groups[x + 1:] if not {e[:2] for e in a} & {e[:2] for e in b}]
    return [writer.made(way) for way in ways if len({e[:2] for e in way}) == len(way)][:ARGUMENTS]


def _beside(writer, text):
    """The one number in which two macros a few lines apart differ, as the other has it, both ways. The arms of an `if` that draw the same in two
    ways share their last commands in the code: the word is then seen through one of the two macros only."""
    found, out = {}, []
    low, high = (writer.code.count('\n', 0, at) + 1 for at in writer.span)
    for n in range(low, high + 1):
        if MACRO.fullmatch(text[n - 1]):
            given = _arguments(text[n - 1], text[n - 1].index('(')) or []
            found[n] = [(lo + len(text[n - 1][lo:hi]) - len(text[n - 1][lo:hi].lstrip()), text[n - 1][lo:hi].strip()) for lo, hi in given]
    for n, mine in found.items():
        for at in (n + 1, n + 2, n + 3):
            other = found.get(at, [])
            apart = [k for k in range(len(mine)) if mine[k][1] != other[k][1]] if len(other) == len(mine) > 3 else []
            if len(apart) == 1 and all(re.fullmatch(r'0x[0-9a-fA-F]+|\d+', side[apart[0]][1]) for side in (mine, other)):
                for line, side, new in ((n, mine, other), (at, other, mine)):
                    lo = writer.starts[line - 1] + side[apart[0]][0]
                    out.append((lo, lo + len(side[apart[0]][1]), new[apart[0]][1]))
    return out


def _more(text, by):
    return f'({text} {"+" if by > 0 else "-"} {abs(by)})'


def _field(number, ours, theirs):
    """What a number packed into a constant word has to be for the word to be the target's, or None when it isn't one field of it."""
    for shift in range(31, -1, -1):
        for width in (16, 12, 8, 4):
            if number >> width or shift + width > 32 or ours >> shift & (1 << width) - 1 != number:
                continue
            if (ours ^ theirs) & ~((1 << width) - 1 << shift) == 0:
                return theirs >> shift & (1 << width) - 1
    return None


def _enclosing(writer, first, last):
    """The lines of a stretch with the `if` that has nothing else in it, or (None, None) where something else is between them."""
    text = [line.strip() for line in writer.code.split('\n')]
    opens, plain = re.compile(r'(?:else\s*)?if\s*\(.*\)\s*\{'), re.compile(r'\}|\}?\s*else\s*\{|')
    while True:
        inner = text[first - 1:last]
        if not all(MACRO.fullmatch(line) or opens.fullmatch(line) or plain.fullmatch(line) for line in inner):
            return None, None
        depth = low = 0
        for ch in ''.join(inner):
            depth += (ch == '{') - (ch == '}')
            low = min(low, depth)
        above = next((n for n in range(first - 1, 0, -1) if text[n - 1]), 0)
        below = next((n for n in range(last + 1, len(text) + 1) if text[n - 1]), 0)
        if not above or not below:
            return None, None
        if low < 0 or not depth and opens.fullmatch(text[above - 1]) and text[below - 1] == '}':
            first = above
            last = below if low == 0 else last
        elif depth > 0:
            last = below
        else:
            return first, last


def macro_lines(writer, mine, target):
    """rewritten(), for a run the C already writes with one macro a line, `gDPLoadSync(cursor++);`: only the lines whose commands the target has
    otherwise are written again, and all of them when it has more or fewer."""
    code, held = writer.code.split('\n'), {}
    for k, (_, _, pair) in enumerate(mine):
        n = {writer.lines.get(i) for i in pair}
        if len(n) != 1 or None in n:
            return None
        held.setdefault(n.pop(), []).append(k)
    found = {n: MACRO.fullmatch(code[n - 1]) for n in held}
    if not all(found.values()) or len({re.sub(r'\s', '', m[1]) for m in found.values()}) != 1:
        return None
    typed = _typed(writer, next(iter(found.values()))[1].strip())
    if typed is None:
        return None
    cursor, kind, members = typed
    lines, edits = sorted(held), []

    def edit(first, last, commands):
        lead = re.match(r'[ \t]*', code[first - 1])[0]
        text = ''.join(f'{lead}{_written(writer, words, cursor, kind, members)}\n' for _, words, _ in commands)
        edits.append((writer.starts[first - 1], writer.starts[last], text))
    if len(mine) == len(target):
        for n in lines:
            some = held[n]
            if some != list(range(some[0], some[-1] + 1)):
                return None
            if any(shape(a) != shape(b) for k in some for a, b in zip(mine[k][1], target[k][1])):
                edit(n, n, target[some[0]:some[-1] + 1])
    elif all(n in held or not code[n - 1].strip() for n in range(lines[0], lines[-1] + 1)):
        edit(lines[0], lines[-1], target)
    return ((lines[0], lines[-1]), edits, '') if edits else None


def macros(source, function, header):
    """[the C with its command blocks as the SDK's macros], by the repair library's own module when this one has it."""
    try:
        module = import_module('..repairs.block_packets_as_gbi_macros', __package__)
        return [text for _, text in module.variants(source=source, name=function, header=header)]
    except (ImportError, RuntimeError):  # (a library from before it, or C it does not read)
        return []


def wanted(fit):
    """Whether the target builds a display list at all (read from its words, nothing is compiled)."""
    return bool(runs(fit.flow, fit.target.words))


def sources(fit, source):
    """[the saved C with its display-list runs written from the target], every run together first, as macros and as blocks. The macros are made
    from the target's own words: fitted first, a word changed for a register's sake would no longer be the command's."""
    function = fit.fn['name']
    if not wanted(fit):
        return []
    read = fit.described(twin_evidence.one_per_line(source, function))
    out = []
    for text in _blocked(read[1]) if read else ():
        text = unread(text, function)
        out += [*macros(text, function, fit.header), text]
    return list(dict.fromkeys(out))[:STARTS]


def _blocked(writer):
    ours, theirs = runs(writer.ours, writer.body.words), runs(writer.theirs, writer.target.words)
    edits, declare = [], ''
    for mine, target in paired(ours, theirs) if ours and theirs else ():
        writer.members, writer.declared = {}, {}
        try:
            made = macro_lines(writer, mine, target) or rewritten(writer, mine, target)
        except (Unwritten, RecursionError):
            continue
        if made and not any(first <= made[0][1] and made[0][0] <= last for (first, last), _ in edits):
            edits.append(made[:2])
            declare = made[2] or declare
    out = []
    if writer.packets and (whole := stretches(writer)):
        kept = [edit for _, more in edits for edit in more if not any(edit[0] < b and a < edit[1] for a, b, _ in whole)]
        out += [writer.made(sorted(whole + kept)), *([writer.made(whole)] if kept else [])]
    for some in ([edits] if len(edits) > 1 else []) + [[edit] for edit in edits]:
        spans = [edit[:2] for (first, last), more in some for edit in more[:1]]
        source = writer.made(sorted(edit for _, more in some for k, edit in enumerate(more)
                                    if not k or not any(low <= edit[0] < high for low, high in spans)))
        out.append(twin_evidence.replace(source, [(writer.span[0], writer.span[0], declare)]) if declare else source)
    return out
