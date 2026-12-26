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
from importlib import import_module

from . import regional_adapt, twin_evidence
from .twin_inlined import unread
from .twin_statements import Unwritten, shape

COMMANDS = {1, 3, 4, 6, *range(0xb1, 0xc1), *range(0xe4, 0x100), 0xd7, 0xd9, 0xda, 0xdb, 0xdc, 0xde, 0xdf, 0xe1, 0xe2, 0xe3}
SHORTEST = 2  # commands of a run
STARTS = 12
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


def runs(flow, words):
    """[[(offset, (word 0, word 1), (its store, the other's))]] of the display-list commands a body writes, in the order of the code."""
    held, piece = {}, _blocks(words)
    for i, ((size, real), base, offset, value) in sorted(flow.stores.items()):
        if size != 4 or real or base is None or base[0] == 'frame':
            continue
        where = held.setdefault((base, piece[i]), [{}])
        if offset in where[-1]:  # (written twice: another list, or the same pointer on another way)
            where.append({})
        where[-1][offset] = value, i
    out = []
    for groups in held.values():
        for given in groups:
            run = [(at, (given[at][0], given[at + 4][0]), (given[at][1], given[at + 4][1])) for at in sorted(given)
                   if at + 4 in given and (_number(given[at][0]) or 0) >> 24 in COMMANDS]
            # The commands of one list lie side by side; a pointer's other members do not. (A second word can look like a command: 0xFFFCF279.)
            phase = Counter(r[0] % 8 for r in run).most_common(1)
            run = [r for r in run if r[0] % 8 == phase[0][0]]
            run = [r for k, r in enumerate(run) if k and run[k - 1][0] == r[0] - 8 or k + 1 < len(run) and run[k + 1][0] == r[0] + 8]
            if len(run) >= SHORTEST:
                out.append(run)
    return sorted(out, key=lambda run: min(min(r[2]) for r in run))


def paired(ours, theirs, back):
    """[(a run of the saved C's code, the target's)] that are one another."""
    if len(ours) == len(theirs):
        return list(zip(ours, theirs))
    out, left = [], list(ours)
    for run in theirs:
        stores = {back.get(j) for _, _, pair in run for j in pair}
        best = max(left, key=lambda mine: sum(i in stores for _, _, pair in mine for i in pair), default=None)
        if best is not None and any(i in stores for _, _, pair in best for i in pair):
            out.append((best, run))
            left.remove(best)
    return out


WIDTHS = {'u32': 4, 's32': 4, 'int': 4, 'unsigned int': 4, 'long': 4, 'unsigned long': 4, 'f32': 4, 'u8': 1, 'char': 1, 's8': 1, 'unsigned char': 1, 'void': 1,
          'u16': 2, 's16': 2, 'u64': 8, 's64': 8, 'long long': 8, 'M2C_UNK': 4}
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
    for mine, target in paired(ours, theirs, writer.back) if ours and theirs else ():
        writer.members, writer.declared = {}, {}
        try:
            made = rewritten(writer, mine, target)
        except (Unwritten, RecursionError):
            continue
        if made and not any(first <= made[0][1] and made[0][0] <= last for (first, last), _ in edits):
            edits.append(made[:2])
            declare = made[2] or declare
    out = []
    for some in ([edits] if len(edits) > 1 else []) + [[edit] for edit in edits]:
        spans = [edit[:2] for _, more in some for edit in more[:1]]
        source = writer.made(sorted(edit for _, more in some for k, edit in enumerate(more)
                                    if not k or not any(low <= edit[0] < high for low, high in spans)))
        out.append(twin_evidence.replace(source, [(writer.span[0], writer.span[0], declare)]) if declare else source)
    return out
