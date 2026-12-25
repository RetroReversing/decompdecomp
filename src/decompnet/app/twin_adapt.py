"""A matched look-alike's C fitted to the function it resembles, by what the compiler makes of it (twin_fit_autopilot.py starts it).

Renaming a donor's symbols is exact for a twin and leaves everything else that differs to a person: agents matched a dozen
functions of one N64 game from an 80-97 % look-alike by moving a record's members to the offsets the target reads, writing the target's
strings and constants, and dropping or adding a statement, each read from the target's own instructions. This does those steps: each round builds the
C, lines it up with the target, and tries what the difference asks for (twin_evidence.py: which token built which instruction;
regional_edits.py: small edits on the line an instruction came from), keeping only what the judge scores lower.

Bounded: BUDGET compiles and SECONDS for one start, probes included. Only the caller records anything.
"""
from __future__ import annotations

import json
import time

from .. import arch as processors
from .. import elfobj, scoring, source_lines, toolchains
from ..network import NetworkError
from . import regional_adapt, regional_edits, twin_evidence
from .twin_evidence import Body

BUDGET = 60      # compiles one start may spend, probes included
SECONDS = 40     # and the time it may take (a compiler under wine is slower than the budget assumes)
ROUNDS = 8       # edits kept, at most
PER_ROUND = 16   # single edits tried a round
# SN's GCC writes no line table the app reads: another GCC of its time says which statement made what, near enough
LINES = {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-G0', '-mips3', '-mgp32', '-mfp32', '-O2', '-g']}
SINGLE = 6       # renames tried one by one when all of them together don't build


class Spent(Exception):
    """The start's compiles are used up."""


class Fit:
    def __init__(self, net, proj, fn, header, settings=None, budget=BUDGET, stop=None):
        from . import lookalike_profiles
        self.net, self.fn, self.header, self.stop = net, fn, header, stop
        self.proj = lookalike_profiles.private(proj, fn, settings)
        self.big = bool(proj['big_endian'])
        self.left = budget
        self.ends = time.monotonic() + SECONDS
        self.spent = 0
        self.syms = net.symbols(proj['id'])
        self.target = Body('', twin_evidence.words(fn['target'] or b'', self.big),
                           {int(r[0]) // 4: (int(r[1]), int(r[2]), 0) for r in json.loads(fn['relocs'] or '[]') if len(r) >= 3})
        self.debug = self._debug(settings)
        self.hint = getattr(processors.get(proj['arch']), 'edit_hint', None)

    def _debug(self, settings):
        """The project with `-g` for this function, or None for a compiler that needs none or takes none (source_lines)."""
        from ..project import compiler_for
        from . import lookalike_profiles
        own = compiler_for(self.net.cfg(self.proj), self.fn['vram'], self.fn)
        flags = list(own.get('flags') or ())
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
        return body

    # -------------------------------------------------------------- what the evidence readers ask for

    def name_at(self, address, call=False):
        known = self.syms.by_addr.get(address)
        return known.name if known is not None else f"{'func' if call else 'D'}_{address:08X}"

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
        found = twin_evidence.layouts(body, self.target, self.probe, self.struct_sizes)
        return [found] if found else []

    def numbers(self, body):
        found = twin_evidence.numbers(body, self.target, self.probe)
        return [found] if found else []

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
                pairs = twin_evidence.aligned(body.words, twin.words)
        at = {k: line for lo, hi, line in spans for k in range(lo // 4, hi // 4)}
        return at if pairs is None else {i: at[j] for i, j in pairs.items() if j in at}

    def statements(self, body):
        """Sources with the constants the target stores and passes, without what it lacks, with what only it does."""
        self.at = self.lines(body)
        seen = twin_evidence.Statements(body, self.target, self.at, self.name_at)
        values, extra, missing = [*seen.values(), *seen.shifts()], seen.extra(), seen.missing()
        out = [values] if len(values) > 1 else []
        out += [[edit] for edit in values[:SINGLE]]
        out += [extra] if len(extra) > 1 else []
        out += [[edit] for edit in [*extra[:SINGLE], *missing[:SINGLE * 2]]]
        moved = twin_evidence.named_members(body, self.target, self.at, self.struct_sizes)
        return ([moved] if moved else []) + [twin_evidence.replace(body.source, group) for group in out]

    def edits(self, body):
        rows, index = {}, 0
        for row, (_, _, own) in enumerate(body.rows):
            if own:
                if index in self.at:
                    rows[row] = self.at[index]
                index += 1
        return regional_edits.edits(body.source, body.rows, rows, self.hint)[:PER_ROUND]

    def run(self, starts, fallback='') -> Body | None:
        """The closest source found from the closest of `starts` (`fallback` when none of them builds), or None."""
        self.best, self.closest, self.log, self.seen = None, None, [], set()
        try:
            for source in starts:
                self._try('start', source)
            if self.best is None and fallback:
                self._try('start', fallback)
            for _ in range(ROUNDS):
                if self.best is None or self.best.exact or not self._round():
                    break
        except Spent:
            pass
        return self.closest

    def _try(self, step, source, sideways=False):
        """Whether `source` became the best: a lower score, or the same one where the target's own numbers say so."""
        if source in self.seen:
            return False
        self.seen.add(source)
        body = self.build(source)
        if body is None:
            return False
        if self.closest is None or body.score < self.closest.score:
            self.closest = body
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
        for step in (self.symbols, self.strings, self.layouts, self.numbers):
            for source in step(self.best):
                if self._try(step.__name__, source, sideways=True):
                    moved = True
                    break
            if self.best.exact:
                return True
        split = twin_evidence.one_per_line(self.best.source, self.fn['name'])
        if split != self.best.source:
            self._try('lines', split, sideways=True)
        for step in (self.statements, self.edits):
            sources, before = step(self.best), self.best
            for source in sources:
                self._try(step.__name__, source)
                if self.best.exact:
                    break
            if self.best is not before:
                return True
        return moved
