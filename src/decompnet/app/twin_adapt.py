"""A matched look-alike's C fitted to the function it resembles, by what the compiler makes of it (twin_fit_autopilot.py starts it).

Renaming a donor's symbols is exact for a twin and leaves everything else that differs to a person: agents matched a dozen
functions of one N64 game from an 80-97 % look-alike by moving a record's members to the offsets the target reads, writing the target's
strings and constants, and dropping or adding a statement, each read from the target's own instructions. This does those steps: each round builds the
C, lines it up with the target, and tries what the difference asks for (twin_evidence.py: which token built which instruction;
twin_records.py: what one element is, and what is passed by pointer;
twin_statements.py: what the target computes and this doesn't, written with its names; regional_edits.py: small edits on the line
an instruction came from), keeping only what the judge scores lower.

Bounded: BUDGET compiles for the first way of lining the two up, four times that for the second (again from the
first's best when it came no closer), twice for a function without branches written from the target alone, and SECONDS, probes included. Only the caller records anything.
"""
from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from dataclasses import replace

from .. import arch as processors
from .. import elfobj, scoring, source_lines, toolchains
from ..arch import mips_values
from ..arch.mips_flow import Flow
from ..network import NetworkError
from . import (
    regional_adapt,
    regional_edits,
    twin_arms,
    twin_bases,
    twin_evidence,
    twin_frame,
    twin_packets,
    twin_reads,
    twin_records,
    twin_statements,
    twin_surplus,
    twin_unset,
    twin_void,
)
from .twin_evidence import Body

BUDGET = 60      # compiles the first climb may spend, probes included (run says what the others may)
SECONDS = 60     # and the time it may take (a compiler under wine is slower than the budget assumes)
ROUNDS = 8       # edits kept, at most
PER_ROUND = 16   # single edits tried a round
# SN's GCC writes no line table the app reads: another GCC of its time says which statement made what, near enough
LINES = {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-G0', '-mips3', '-mgp32', '-mfp32', '-O2', '-g']}
AFTER = 16       # proposals still tried in a round once one of them helped: the rest are made for a source left behind
SINGLE = 6       # renames tried one by one when all of them together don't build
ARITHMETIC = {24, 25, 26, 27, 34, 35, 36, 37, 38, 39, 42, 43}  # mult, div, sub, and, or, xor, nor, slt (addu builds addresses too)


def _conditional(word):
    """A MIPS branch that may or may not be taken (`beq $zero, $zero` is how the compiler writes `b`)."""
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    if op in (4, 20):
        return rs != rt
    if op == 1:
        return rt < 4 or bool(rs)
    return op in (5, 6, 7, 21, 22, 23) or op == 17 and rs == 8


COMPARISONS = ('==', '!=', '<', '>=', '<=', '>')


class Spent(Exception):
    """The start's compiles are used up."""


class Fit:
    def __init__(self, net, proj, fn, header, settings=None, budget=BUDGET, stop=None):
        from . import lookalike_profiles
        self.net, self.fn, self.header, self.stop, self.settings = net, fn, header, stop, settings
        self.proj = lookalike_profiles.private(proj, fn, settings)
        self.big = bool(proj['big_endian'])
        self.left = self.budget = budget
        self.ends = time.monotonic() + SECONDS
        self.spent = 0
        self.syms = net.symbols(proj['id'])
        self.target = Body('', twin_evidence.words(fn['target'] or b'', self.big),
                           {int(r[0]) // 4: (int(r[1]), int(r[2]), 0) for r in json.loads(fn['relocs'] or '[]') if len(r) >= 3})
        self.target.refs.update(twin_evidence.unrecorded(self.target.words, self.target.refs, fn['vram']))
        self.flow = Flow(self.target.words, self.target.refs, fn['vram'])
        self.debug = self._debug(settings)
        self.hint = getattr(processors.get(proj['arch']), 'edit_hint', None)

    def _debug(self, settings):
        """The project with `-g` for this function, or None for a compiler that needs none or takes none (source_lines)."""
        from ..project import compiler_for
        from . import lookalike_profiles
        own = compiler_for(self.net.cfg(self.proj), self.fn['vram'], self.fn)
        flags = list(own.get('flags') or ())
        self.with_g = {'toolchain': own.get('toolchain'), 'flags': [*flags, '-g']} if '-g' not in flags and not own.get('cmd') else None
        if own.get('cmd') or not source_lines.debug_twin_cmd([*flags, '{src}'], own.get('toolchain') or ''):
            return None
        self.other = lookalike_profiles.private(self.proj, self.fn, LINES) if toolchains.installed(LINES['toolchain']) else None
        return lookalike_profiles.private(self.proj, self.fn, {'toolchain': own['toolchain'], 'flags': [*flags, '-g']})

    def _object(self, source):
        if self.left <= 0 or time.monotonic() > self.ends or self.stop is not None and self.stop.is_set():
            raise Spent
        self.left -= 1
        self.spent += 1
        try:
            result = self.net._compile(self.proj, self.header, source, self.fn)
        except NetworkError:
            return None
        return result.obj if result.ok and result.obj else None

    def _read(self, source, obj):
        found = elfobj.extract_function(obj, self.fn['name'])
        if found is None:
            return None
        refs = {}
        for r in found.relocs:
            refs[r.offset // 4] = (r.type, r.symbol, twin_evidence._low(r.addend & 0xffff) if r.type == twin_evidence.LO16 else r.addend)
        return Body(source, twin_evidence.words(found.code, self.big), refs, obj)

    def probe(self, source):
        obj = self._object(source)
        return self._read(source, obj) if obj else None

    def build(self, source) -> Body | None:
        """The source compiled and judged as an attempt is, recording nothing."""
        obj = self._object(source)
        body = self._read(source, obj) if obj else None
        if body is None:
            return None
        candidate, verdict, _ = self.net._evaluate(self.fn, self.proj, obj)
        if candidate is None:
            return None
        diff = scoring.diff(self.net._target_obj(self.fn, self.proj), candidate)
        body.exact = bool(verdict if verdict is not None else diff.bytes_match)
        body.score = 0 if body.exact else max(1, diff.score)
        body.rows = diff.rows
        body.pairs = twin_evidence.row_pairs(diff.rows, body.words, self.target.words)
        if not body.exact and self.computed:
            body.flow = Flow(body.words, body.refs, self.fn['name'])
            body.plain, body.pairs = body.pairs, twin_statements.realigned(body, self.flow)
        return body

    # -------------------------------------------------------------- what the evidence readers ask for

    def name_at(self, address, call=False):
        known = self.syms.by_addr.get(address)
        return known.name if known is not None else f"{'func' if call else 'D'}_{address:08X}"

    def read(self, address, size):
        try:
            return self.net.reader(self.proj, self.fn)(address, size)
        except (NetworkError, OSError):
            return None

    def read_text(self, address):
        """The C literal for the text at an address, or None when there is none."""
        try:
            data = self.net.reader(self.proj, self.fn)(address, 128)
        except (NetworkError, OSError):
            return None
        text = bytes(data or b'').split(b'\0')[0]
        if not data or b'\0' not in bytes(data) or not all(32 <= c < 127 or c in (9, 10) for c in text):
            return None
        return '"' + text.decode('ascii').replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t') + '"'

    def struct_sizes(self, source, items):
        count = sum(2 * len(s.members) + 1 for s in items)
        obj = self._object(regional_adapt.probe(source, items))
        values = regional_adapt.read_probe(obj, count) if obj else None
        return regional_adapt.layouts(values, items) if values else None

    # -------------------------------------------------------------- steps: each returns the sources to judge, best first

    def strings(self, body):
        found = twin_evidence.strings(body, self.target, self.probe, self.read_text, self.name_at)
        return [found] if found else []

    def symbols(self, body):
        from .twins import _declared, apply
        names, edits, declared = twin_evidence.symbols(body, self.target, self.probe, self.syms.resolve, self.name_at,
                                                       self.header, self.fn['name'])
        if not names and not edits:
            return []
        source = twin_evidence.replace(body.source, edits)
        if declared:
            source = twin_evidence.before(source, self.fn['name'], '\n'.join(declared.values()) + '\n')
        def renamed(source, names):
            return _declared(self.header, self.header, names, self.fn['name']) + apply(source, names)
        # (one rename the C can't take, a callee with another signature, leaves the others worth having)
        single = [renamed(body.source, {old: new}) for old, new in names.items()][:SINGLE] if len(names) + len(edits) > 1 else []
        return [renamed(source, names) if names else source, *([source] if edits and names else []), *single]

    def layouts(self, body):
        found = [twin_evidence.layouts(replace(body, pairs=pairs), self.target, self.probe, self.struct_sizes)
                 for pairs in ([body.pairs] if body.plain in (None, body.pairs) else [body.pairs, body.plain])]
        return [source for source in dict.fromkeys(found) if source]

    def numbers(self, body):
        if body.flow:
            body = replace(body, pairs=twin_statements.alike(body, self.flow))
        found = [twin_evidence.numbers(body, self.target, self.probe, shared) for shared in (True, False)]
        return [source for source in dict.fromkeys(found) if source]

    def lines(self, body):
        """{instruction: C line}, from the compiler's line table: this object's, else one built again with `-g`, whose
        instructions are lined up with this one's (KMC GCC writes other code with it, mostly in another order)."""
        spans = source_lines.locations(body.obj, self.fn['name'])
        pairs = None
        if not spans and self.debug is not None:
            keep, self.proj = self.proj, self.debug
            try:
                twin = self.probe(body.source)
            finally:
                self.proj = keep
            if twin is not None:
                spans = source_lines.locations(twin.obj, self.fn['name'])
                if not spans and self.debug is not self.other:
                    self.debug = self.other  # (its objects carry no line table)
                    return self.lines(body)
                pairs = twin_evidence.rebuilt(body.words, twin.words)
        at = {k: line for lo, hi, line in spans for k in range(lo // 4, hi // 4)}
        return at if pairs is None else {i: at[j] for i, j in pairs.items() if j in at}

    def pooled(self, body):
        found = twin_evidence.pooled(body, self.target, self.flow, self.read, self.fn['name'], self.big)
        return [found] if found else []

    def described(self, source):
        """(the source's Body with its flow, a Writer of it) for a step that starts from a whole source, or None."""
        self.computed, self.left = True, self.budget
        try:
            body = self.build(twin_statements.one_name_each(source))
            if body is None or not body.flow:
                return None
            self.at = self.lines(body)
            return body, self._writer(body)
        except Spent:
            return None

    def _writer(self, body):
        writer = twin_statements.Writer(body, self.target, self.at, self.name_at, self.struct_sizes, self.fn['name'], self.flow, self.header,
                                        self.read_text, self.syms.name_at, self.syms.resolve,
                                        self.read if self.big else None)
        writer.packets = twin_packets.statements(writer)
        return writer

    def parameters(self, body):
        self.at = {}
        if not body.flow:
            return []
        from . import twin_params
        writer = self._writer(body)
        return writer.parameters() + twin_params.rearranged(writer)  # (one more at a time first: the whole list only where that is closer)

    def records(self, body):
        self.at = {}
        named = (self._writer(body).signature or (0, 0, None))[2] if body.flow else None
        return twin_records.records(body, self.target, self.flow, self.syms.resolve, self.name_at,
                                    [name for name, _ in named], self.fn['name']) if named is not None else []

    def vectors(self, body):
        self.at = {}
        return twin_records.vectors(body, self.flow, self._writer(body).signature, self.struct_sizes) if body.flow else []

    def exchanged(self, body):
        return twin_records.exchanged(body, self.flow, self.struct_sizes) if body.flow else []

    def stepped(self, body):
        return twin_records.stepped(body.source, self.fn['name'], self.target.words)

    def strides(self, body):
        return twin_records.strides(body, self.flow, self.struct_sizes) if body.flow else []

    def result(self, body):
        """The source returning nothing, where the target hands nothing back (twin_void.py)."""
        made = twin_void.source(body.source, self.fn['name']) if twin_void.returns_nothing(self.flow) else None
        return [made] if made else []

    def elements(self, body):
        """Sources setting the element of a local array the target stores and this doesn't (twin_frame.py)."""
        if not body.flow:
            return []
        return twin_frame.sources(body, self.target, self.flow, self.lines(body), self.fn['name'], twin_evidence._text)

    def frame(self, body):
        """Sources without a local nothing names, where the stack frames differ (twin_frame.py)."""
        framed = any(marker.strip() and '$sp' in theirs + ours for marker, theirs, ours in body.rows)
        return twin_frame.unused(body.source, self.fn['name']) if framed else []

    def bases(self, body):
        """Sources reaching memory through another pointer where the target's base holds another value (twin_bases.py)."""
        if not body.flow:
            return []
        lines = self.lines(body)
        return twin_bases.exchanges(body.source, self.fn['name'], twin_bases.differing(body, self.target, self.flow, lines, self.syms.resolve))

    def surplus(self, body):
        """Sources without a condition that calls what the target calls less often (twin_surplus.py)."""
        made, wanted = self._effects(body), self._effects(self.target)
        more = {kind[1] for kind, count in made.items() if kind[0] == 'call' and count > wanted[kind]}
        names = {symbol for i, (_, symbol, _) in body.refs.items()
                 if body.words[i] >> 26 == 3 and (symbol if (found := self.syms.resolve(symbol)) is None else found) in more}
        return twin_surplus.sources(body.source, self.fn['name'], names)

    def reads(self, body):
        """Sources reading through a global the member the target reads, or testing the other way (twin_reads.py)."""
        if not body.flow:
            return []
        return [*twin_reads.members(body, self.target, self.flow, self.fn['name'], self.name_at, self.syms.resolve),
                *twin_reads.direct(body, self.flow, self.fn['name']), *twin_reads.negated(body, self.target, self.lines(body))]

    def statements(self, body):
        """Sources with the constants the target stores and passes, without what it lacks, with what only it does."""
        self.at = self.lines(body)
        seen = twin_evidence.Statements(body, self.target, self.at, self.name_at)
        values, extra, missing = [*seen.values(), *seen.shifts()], self._droppable(body.source, seen.extra()), seen.missing()
        out = [values] if len(values) > 1 else []
        out += [[edit] for edit in values[:SINGLE]]
        out += [extra] if len(extra) > 1 else []
        out += [[edit] for edit in [*extra[:SINGLE], *missing[:SINGLE]]]
        out += seen.switched()[:SINGLE]
        moved = twin_evidence.named_members(body, self.target, self.at, self.struct_sizes)
        arms = twin_arms.sources(self._writer(body), self.read, 'big' if self.big else 'little') if body.flow and 'switch' in body.source else []
        written = arms + self._writer(body).sources(extra) if body.flow else []
        written += self._writer(body).ordered() if body.flow else []
        written += self._conditions(body) if body.flow else []
        written += twin_statements.chained(body, self.flow, self.fn['name']) if body.flow else []
        written += twin_packets.arguments(writer) if body.flow and (writer := self._writer(body)).packets else []
        return ([moved] if moved else []) + written + [twin_evidence.replace(body.source, group) for group in out]

    def _droppable(self, source, extra):
        """The statements to drop, without those that set what a statement kept still reads."""
        name = self.fn['name']
        for _ in range(len(extra)):
            lost = twin_unset.unset(twin_evidence.replace(source, extra), name) - self.unset
            if not lost:
                return extra
            kept = [edit for edit in extra if not twin_unset.unset(twin_evidence.replace(source, [edit]), name) & lost]
            if len(kept) == len(extra):  # (set in two places, both dropped: the first of them stays)
                named = {one[0] for one in lost}
                stays = next((edit for edit in extra if named & twin_unset.names(source[edit[0]:edit[1]])), extra[0])
                kept = [edit for edit in extra if edit != stays]
            extra = kept
        return extra

    def _conditions(self, body):
        from . import twin_params
        writer, out = self._writer(body), []
        for write, in twin_params.tests(writer):
            writer._try(out, write)
        return out

    def edits(self, body):
        rows, index = {}, 0
        for row, (_, _, own) in enumerate(body.rows):
            if own:
                if index in self.at:
                    rows[row] = self.at[index]
                index += 1
        return regional_edits.edits(body.source, body.rows, rows, self.hint)[:PER_ROUND]

    computed, closest_settings, unset = False, None, frozenset()
    floor: Counter = Counter()  # calls and stores a source must keep, of those of the C this fit goes on from
    steps: frozenset | set = frozenset()  # and the names its loops step (twin_unset.stepped)
    flow = None
    floor_body = None  # its compile, for where it puts each value (misplaced)
    floor_source = ''  # that C, whose conditions what the fit returns may not turn round (regional_edits.inverted)
    had: Counter = Counter()  # and what its code held (_written)

    def _effects(self, body):
        """Its calls by callee, its stores (by address where one is known, else by size; frame stores left out), how many
        conditional branches it makes, the constants they compare with and what the path of each equality does first."""
        flow = self.flow if body is self.target and self.flow else Flow(body.words, body.refs, self.fn['name'])
        out = Counter()

        def address(name):
            return name if isinstance(name, int) else self.syms.resolve(name)
        for i, word in enumerate(body.words):
            if word >> 26 == 3:
                name = body.refs[i][1] if i in body.refs else word & 0x3ffffff
                found = address(name)
                out['call', name if found is None else found] += 1
            elif word >> 26 == 0 and word & 63 == 9:
                out['call', None] += 1
            elif _conditional(word):
                out['branch',] += 1
        for (size, _), base, offset, _ in flow.stores.values():
            if base[0] == 'frame':
                continue
            at = address(base[1]) if base[0] == 'address' else None
            if at is not None:
                out['store', size, at + base[2] + offset & 0xffffffff] += 1
            elif base[0] == 'int':
                out['store', size, base[1] + offset & 0xffffffff] += 1
            else:
                out['store', size] += 1  # (offsets are what the fit may still be putting right)
        return out + self._compared(body, flow) + self._through(body, flow)

    def _through(self, body, flow):
        """Which pointer each member is read and written through, where it is a global's, a parameter or a call's result.
        `trackPathTable->m8` became `cameraActor->m8`, another object's member of the same number, and scored closer."""
        def spelled(base, offset):
            while base[0] == 'op' and base[1] == '+' and base[3][0] == 'int':
                base, offset = base[2], offset + base[3][1] & 0xffffffff
            if base[0] == 'param':
                return base, offset
            if base[0] == 'call':
                name = body.refs[base[1]][1] if base[1] in body.refs else body.words[base[1]] & 0x3ffffff
            elif base[0] == 'load' and base[2][0] == 'address':
                name, base = base[2][1], ('global', base[2][2] + base[3])
            else:
                return None
            found = name if isinstance(name, int) else self.syms.resolve(name)
            name = name if found is None else found
            if base[0] == 'call':
                return ('result', name), offset
            if isinstance(name, str):  # (a symbol with no known address: its name and the offset from it)
                return ('global', name, base[1]), offset
            return ('global', name + base[1] & 0xffffffff), offset

        out = Counter()
        for size, base, offset in flow.loads.values():
            if found := spelled(base, offset):
                out['read', size[0], *found] = 1  # (how often one is read again is the compiler's business)
        for (size, _), base, offset, _ in flow.stores.values():
            if found := spelled(base, offset):
                out['write', size, *found] += 1
        return out

    def _compared(self, body, flow):
        """The constants its branches compare with, and for each equality what the path that found it equal does first.
        A switch's `0x80000001` became `0xC0000003`, so two cases tested one number and one was never taken: every call
        and store stayed, and it scored closer (func_8015FACC of one N64 game)."""
        out = Counter()
        for at, (condition, goes) in flow.tests.items():
            if not (isinstance(condition, tuple) and condition[0] == 'op' and condition[1] in COMPARISONS):
                continue
            for side, value in enumerate(condition[2:4]):
                while value[0] == 'cast':
                    value = value[2]
                if value[0] not in ('int', 'float') or not value[1]:
                    continue
                if condition[1] in ('==', '!='):
                    out['compare', '==', value[1]] += 1
                    first = self._first(body, flow, goes if condition[1] == '==' else at + 2)
                    if first is not None:
                        out['arm', value[1], first] += 1
                else:  # (`>=` is `<` turned round; on which side the number stands is what it means)
                    out['compare', '<', value[1], side] += 1
        return out

    def _first(self, body, flow, at):
        """The first call, or constant stored outside the frame, on the straight way on from `at`; None past another test."""
        for _ in range(48):
            if not 0 <= at < len(body.words) or at in flow.tests:
                return None
            if at in flow.calls:
                name = body.refs[at][1] if at in body.refs else body.words[at] & 0x3ffffff
                found = name if isinstance(name, int) else self.syms.resolve(name)
                return 'call', name if found is None else found
            word = body.words[at]
            jumps = word >> 26 == 2  # (`j`: the store in its delay slot is on the way)
            for i in (at, at + 1)[:1 + jumps]:
                if i in flow.stores:
                    _, base, _, value = flow.stores[i]
                    if base[0] != 'frame' and value and value[0] == 'int':
                        return 'stored', value[1]
            if jumps:
                at = flow._inside(at, word)
                if at is None:
                    return None
            elif word >> 26 == 0 and word & 63 == 8:
                return None
            else:
                at += 1
        return None

    def _places(self, body):
        """Which value goes where: {('store', size, address) or ('passed', callee, n): the values it gets}, every address a number
        and every load by the address it reads. Where a value can't be spelled (a merge of paths) nothing is said."""
        flow = self.flow if body is self.target and self.flow else Flow(body.words, body.refs, self.fn['name'])

        def number(name):
            return name if isinstance(name, int) else self.syms.resolve(name)

        def callee(i):
            name = body.refs[i][1] if i in body.refs else body.words[i] & 0x3ffffff
            found = number(name)
            return name if found is None else found

        def spelled(value):
            if not isinstance(value, tuple) or not value:
                return value
            if value[0] in ('def', 'phi', 'high'):
                raise LookupError
            if value[0] == 'address':
                at = number(value[1])
                return ('address', value[1], value[2]) if at is None else ('at', at + value[2] & 0xffffffff)
            if value[0] == 'call':
                return ('call', callee(value[1]), value[2])
            if value[0] == 'load':
                base = spelled(value[2])
                if isinstance(base, tuple) and base[0] == 'at':
                    return ('load', value[1], ('at', base[1] + value[3] & 0xffffffff), 0)
                return ('load', value[1], base, value[3])
            return tuple(spelled(one) for one in value)

        out = defaultdict(Counter)

        def put(key, value):
            try:
                out[key][spelled(value)] += 1
            except LookupError:
                pass
        for (size, _), base, offset, value in flow.stores.values():
            at = number(base[1]) if base[0] == 'address' else None
            if at is not None:
                put(('store', size, at + base[2] + offset & 0xffffffff), value)
            elif base[0] == 'int':
                put(('store', size, base[1] + offset & 0xffffffff), value)
        for i, passed in flow.calls.items():
            for n, value in passed.items():
                if value and value[0] == 'load':
                    put(('passed', callee(i), n), value)
                    # (through a pointer that paths merged the value has no spelling, but the member it reads does)
                    out['member', callee(i), n][value[1], value[3]] += 1
        return out

    def misplaced(self, body, before):
        """Whether `body` moves a value off the place where the target puts it and `before` put it, or has two values in each
        other's places. Either is another program, and can score closer than the right one: two loads scheduled the other way
        round line up crosswise, and renaming both globals left two register rows where the true C had two operand rows
        (func_801626A4 of one N64 game)."""
        made, wanted = self._places(body), self._places(self.target)
        had = self._places(before) if before is not None else {}
        if any(made[key][value] < min(count, wanted.get(key, Counter())[value])
               for key, values in had.items() if key in made for value, count in values.items()):  # (none at all: `lost`)
            return True
        crossed = [(key, value) for key, values in made.items() if key in wanted for value in values - wanted[key]]
        return any(a != b and x != y and wanted[a][y] > made[a][y] and wanted[b][x] > made[b][x]
                   for a, x in crossed for b, y in crossed)

    def _written(self, body):
        """Everything a source can put into its code that has to come from the target: each constant, member offset and shift
        amount with the instruction using it, each arithmetic operation, each global by its address, each callee and store, and
        each constant stored or passed with where it goes."""
        refs = body.refs
        out = Counter({kind: count for kind, count in self._effects(body).items() if kind[0] in ('call', 'store')})
        for i, value in twin_evidence.values(body.words, set(refs)).items():
            out['number', body.words[i] >> 26, value & 0xffffffff] += 1
        for i, word in enumerate(body.words):
            op, funct = word >> 26, word & 63
            # `li`, by the 16 bits it loads whichever way: an `s16` local builds with `addiu` what the target builds with `ori`
            if op in (9, 13) and not word >> 21 & 31 and word & 0xffff and i not in refs:
                out['li', word & 0xffff] += 1
            if word and op == 0 and funct in (0, 2, 3):
                out['shift', funct, word >> 6 & 31] += 1
            elif op == 0 and funct in ARITHMETIC and (funct != 37 or word >> 16 & 31):  # (`or` with $zero is a move)
                out['operation', funct] += 1
            elif op == 17 and word >> 21 & 31 in (16, 17, 20) and funct not in (6, 50, 60, 62):  # (moves and compares aside)
                out['float operation', word >> 21 & 31, funct] += 1
        stores, calls = mips_values.read(body.words, refs)
        for i, arguments in calls.items():
            callee = refs.get(i, (0, None, 0))[1]
            found = callee if isinstance(callee, int) or callee is None else self.syms.resolve(callee)
            for n, value in arguments.items():
                if value and value[0] == 'int':
                    out['argument', callee if found is None else found, n, value[1]] += 1
        for size, value, base, offset, _ in stores.values():
            if value and value[0] == 'int' and value[1] and base != 29:
                out['stored', size, offset, value[1]] += 1
        for kind, symbol, addend in refs.values():
            if kind not in (twin_evidence.LO16, twin_evidence.GPREL16):
                continue
            base = symbol if isinstance(symbol, int) else self.syms.resolve(symbol)
            if base is not None:
                out['address', base + addend & 0xffffffff] += 1
        return out

    def invents(self, body):
        """Whether `body` holds more of something than the target does and than the C the fit began from did: nothing read
        it from the function, so it is another program however close it scores. A `* 4` went to `* 2` for a shift the target
        has nowhere, `+ 0x104` to another call's 0x233, and a self-update read a global the target loads once."""
        wanted = self._written(self.target)
        return any(count > max(wanted[kind], self.had[kind]) for kind, count in self._written(body).items() if kind[0] != 'li')

    def lost(self, body, before):
        """Whether `body` lacks a call, a store or a condition the target makes and `before` made."""
        made, had, wanted = self._effects(body), self._effects(before), self._effects(self.target)
        return any(made[kind] < min(count, wanted[kind]) for kind, count in had.items()) or self.misplaced(body, before)

    def dropped(self, body):
        """Whether `body` lacks a number that the target adds or loads and the C the fit began from did. A loop's end,
        `&D + 0x140`, took the 0 of the load lined up with it: one instruction fewer, closer, and a loop that never ends.
        The `else` arm's `v = 0x8521;` was dropped from a draft, its local still set by the other arm: closer, and wrong."""
        made, wanted = self._written(body), self._written(self.target)
        return any(made[kind] < min(count, wanted[kind]) for kind, count in self.had.items()
                   # (addiu; an offset in a load or store may fold)
                   if kind[0] == 'li' or kind[0] == 'number' and kind[1] == 9 and kind[2])

    def _keeps(self, body):
        """Whether what the fit returns still makes the calls, stores and conditional branches the target makes too, of those
        the C it began from made (`floor`). A closer score has come from deleting a store (the line whose instructions lined up
        with none: the store sat in a call's delay slot) or an `if` around two writes, which is a wrong program. The climb may
        pass through such a source: a statement goes before it is written back elsewhere."""
        if body.exact:
            return True
        if self.floor_source and (regional_edits.inverted(self.floor_source, body.source)
                                  or regional_edits.emptied_label(self.floor_source, body.source)):
            return False
        if self.steps and twin_unset.unstepped(body.source, self.fn['name'], self.steps):
            return False
        if self.had and (self.invents(body) or self.dropped(body)):
            return False
        if self.misplaced(body, self.floor_body):
            return False
        if not self.floor:
            return True
        made, wanted = self._effects(body), self._effects(self.target)
        return not any(made[kind] < min(count, wanted[kind]) for kind, count in self.floor.items())

    def run(self, starts, fallback='', of='') -> Body | None:
        """The closest source found from the closest of `starts` (`fallback` when none of them builds), or None.
        `of`: the C the starts were made from, whose locals they may not have lost the value of."""
        self.closest, self.log = None, []
        starts, fallback = [twin_statements.one_name_each(s) for s in starts], twin_statements.one_name_each(fallback)
        if of:
            of, name = twin_statements.one_name_each(of), self.fn['name']
            was, had = twin_unset.unset(of, name), twin_unset.declared(of, name)
            starts = [s for s in starts if not any(one[0] in had for one in twin_unset.unset(s, name) - was)]
        self.unset = set().union(*(twin_unset.unset(s, self.fn['name']) for s in [*starts, fallback] if s))
        keep = self.proj, self.debug, self.settings, self.with_g
        # Lined up by what the instructions are, then by what they compute (which finds the statements and members of a body
        # written longer or shorter, but takes a row of the same numbers for one that moved): each reaches some the other doesn't.
        # What the first came closest with is then where the second goes on from.
        first = at = None
        for self.computed, again in ((False, False), (True, False), (True, True)):
            if again and self.closest is not first:
                break
            self.left = self.budget * (4 if self.computed else 1)  # (it has more to propose)
            self.proj, self.debug, self.settings, self.with_g = at if again else keep
            self._climb([first.source] if again else starts, fallback)
            if self.closest is None or self.closest.exact:
                break
            if not self.computed:
                first, at = self.closest, (self.proj, self.debug, self.settings, self.with_g)
        if self.closest is not None and not self.closest.exact and self.closest.flow:
            # A function that never branches can also be written from the target alone, which is a start of its own.
            self.at, self.left = {}, self.budget * 2
            self.proj, self.debug, self.settings, self.with_g = at if self.closest is first else (self.proj, self.debug, self.settings, self.with_g)
            try:
                self._climb(self._writer(self.closest).straight(), '')
            except Spent:  # (reading the struct sizes takes a compile, and the time was up)
                pass
        if self.closest is not None and not self.closest.exact:  # (last: dropped earlier, it sends the climb elsewhere)
            self._trim()
        self.settings = self.closest_settings if self.closest else self.settings
        return self.closest

    def _trim(self):
        """The closest without its unread locals, where that is closer."""
        self.left = 5
        keep, self.settings = self.settings, self.closest_settings
        if self.settings != keep:
            from . import lookalike_profiles
            self.proj = lookalike_profiles.private(self.proj, self.fn, self.settings)
        try:
            for source in self.frame(self.closest):
                body = self.build(source)
                if body is not None and body.score < self.closest.score and self._keeps(body):
                    self.closest = body
        except Spent:
            pass

    def _climb(self, starts, fallback):
        self.best, self.seen = None, set()
        try:
            for source in starts:
                self._try('start', source)
            if self.best is None and fallback:
                self._try('start', fallback)
            for _ in range(ROUNDS):
                if self.best is None or self.best.exact or not self._round() and not self._debugged():
                    break
        except Spent:
            pass

    def _debugged(self):
        """Whether the best is closer built with `-g`, which schedules KMC GCC's code another way: the fit goes on with it then."""
        if self.debug is None or self.debug is self.other or not self.with_g:
            return False
        keep, was = self.proj, self.best
        self.proj = self.debug
        body = self.build(was.source)
        if body is None or body.score >= was.score:
            self.proj = keep
            return False
        self.best, self.debug, self.settings, self.with_g = body, None, self.with_g, None
        # (no source may have passed `_keeps` yet, so there may be no closest: the climb goes on from the best either way)
        if (self.closest is None or body.score < self.closest.score) and self._keeps(body):
            self.closest, self.closest_settings = body, self.settings
        self.seen = {was.source}
        self.log.append(('-g', body.score))
        return True

    def _try(self, step, source, sideways=False):
        """Whether `source` became the best: a lower score, or the same one where the target's own numbers say so."""
        if source in self.seen:
            return False
        self.seen.add(source)
        if twin_unset.unset(source, self.fn['name']) - self.unset:  # (closer, maybe, but it reads a local whose value it dropped)
            return False
        body = self.build(source)
        if body is None:
            return False
        if not self.floor:
            self.floor = self._effects(body)  # (the first source that builds: the C the fit began from)
            self.floor_source, self.floor_body = source, body
            self.had = self._written(body)
            self.steps = self.steps or twin_unset.stepped(source, self.fn['name'])
        if (self.closest is None or body.score < self.closest.score) and self._keeps(body):
            self.closest, self.closest_settings = body, self.settings
        if self.best is not None and (self._shape(body), body.score) >= (self._shape(self.best), self.best.score + sideways):
            return False
        self.best = body
        self.log.append((step, body.score))
        return True

    @staticmethod
    def _shape(body):
        """The score without its registers. One instruction fewer renumbers every temporary after it, so a right edit can raise
        the score; the search goes by what the instructions are, and the closest score it saw is what it returns."""
        return body.score - scoring.PENALTY_REGALLOC * sum(marker.strip() == 'r' for marker, _, _ in body.rows)

    def _round(self):
        """Every evidence step once, then the first single edit that helps. False when nothing did."""
        moved = False
        for step in (self.symbols, self.strings, self.records, self.stepped, self.strides, self.vectors, self.exchanged, self.layouts, self.numbers,
                     self.pooled, self.parameters, self.result, self.elements, self.bases, self.surplus,
                     self.reads):
            before = self.best
            for source in step(before):
                if self._try(step.__name__, source, sideways=self.best is before):
                    moved = True
                    if step not in (self.parameters, self.bases):  # (several build and come closer: the closest is the one)
                        break
            if self.best.exact:
                return True
        split = twin_evidence.one_per_line(self.best.source, self.fn['name'])
        if split != self.best.source:
            self._try('lines', split, sideways=True)
        for step in (self.statements, self.edits):
            sources, before = step(self.best), self.best
            tried = 0
            for source in sources:
                tried += self.best is not before
                self._try(step.__name__, source)
                if self.best.exact or tried >= AFTER:
                    break
            if self.best is not before:
                return True
        return moved
