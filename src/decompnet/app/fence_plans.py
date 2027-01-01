"""The `do { } while (0)` depths that give every value the target's register, solved from the compiler's own allocation table.

GCC's `global.c` hands out registers in the order of `floor_log2(refs) * refs / live_length`; a reference inside a one-shot
loop counts once more and the loop emits no code, so fences move values up that order. The fence families deepen one
statement at a time and ask the judge, and the wanted order often needs four or five statements at depths of their own,
where every step on the way scores the same or worse. The repair library solves for all of them together
(`fence_depths`, which has the arithmetic) but never compiles, so the family had to be asked by hand
(the match-function skill's fence_solver.py) and no search of the app reached what it reaches.

Here the candidate is compiled once with `-dl -dg -dp`, then once per place a fence can stand, and the library replays the
allocator with every combination a beam search reaches. At most `PLANS` children come out, the likeliest first, each judged
like any other. Compiles, not judgments, are the cost (about 0.1 s each, `PLACES` at most, `JOBS` at a time), so it is
asked only for a source whose rows say that registers are what is left (`worth`).

agbcc and old_agbcc only: the replay is their Thumb register file."""
from __future__ import annotations

import dataclasses
import logging
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..network import NetworkError

log = logging.getLogger('decompdecomp')

FAMILY = 'fence_depth_plan'
FAMILIES = (FAMILY,)
SINGLE = 'deep_statement_fence'  # the library's own family for one fence
TOOLCHAINS = ('agbcc', 'old_agbcc')
DUMPS = ('-dl', '-dg', '-dp')
PLACES = 90
PLANS = 12
JOBS = 2
OTHER_ROWS = 2  # rows that are no register's: with more, what the C lacks comes before the order of its registers


def other_rows(rows) -> int:
    """How many of the judge's rows differ in more than a register."""
    return sum(row[0].strip() not in ('', 'r') for row in rows or () if row)


def worth(rows, others=OTHER_ROWS) -> bool:
    return any(row and row[0] == 'r' for row in rows or ()) and other_rows(rows) <= others


def covers(profile) -> bool:
    return profile.get('toolchain') in TOOLCHAINS


class Dumps:
    """The allocator's dumps of a source under one profile: [.lreg, .greg, assembly], each cut to the function."""

    def __init__(self, profile, header, name, folder):
        from .. import project
        flags = [*(profile.get('flags') or ()), *DUMPS]
        config = project.compiler_config(Path(folder), {'compiler': {**profile, 'flags': flags}})
        command = list(config.cmd)
        if command[1:2] == ['-c']:
            command[2] += ' && :'  # (not the pack's own line, whose direct run never writes the assembly down)
        self.config, self.header, self.name = dataclasses.replace(config, cmd=command, identity=None), header, name

    def of(self, source):
        from .. import compiler
        seen = {}

        def sink(work):
            for path in Path(work).rglob('*'):
                if path.suffix in ('.lreg', '.greg', '.s') and path.is_file():
                    seen[path.suffix] = path.read_text(errors='replace')
        with compiler.capture_artifacts(sink):
            result = compiler.compile_source(self.config, self.header, source)
        if not result.ok or len(seen) != 3:
            return None
        return [self.section(seen['.lreg']), self.section(seen['.greg']), self.code(seen['.s'])]

    def section(self, dump):
        return next((';; Function ' + part for part in dump.split(';; Function ')
                     if part.split(maxsplit=1)[:1] == [self.name]), '')

    def code(self, text):
        at = text.find(f'\n{self.name}:\n')
        return text[at + 1:text.find('\n.Lfe', at)] if at >= 0 else ''


def library(function, *arguments):
    """An answer of the Rust library's `fence_depths`, or None when it has none."""
    try:
        return rust_answer(function, *arguments)
    except NetworkError as error:  # it kept ending its proposal worker: no plan, and the other repairs go on
        log.warning('%s', error)
        return None


def rust_answer(function, *arguments):
    """`library`'s call; the server's runs in a proposal worker (offload.EXTRA)."""
    from ..repairs import _library, _rust
    try:
        return _rust.call(f'fence_depths.{function}', *arguments)
    except (_rust.RepairDeclined, _library.LibraryMissing):
        return None


def variants(source, name, header, profile, rows, limit=PLANS, others=OTHER_ROWS, most=PLACES,
             check=lambda: None) -> list[tuple[str, str]]:
    """[(family, child)] of the plans that bring the most values into the target's registers, the best first. `check` is the
    caller's deadline and Stop, asked after each compile: a long function takes a minute of them."""
    if not covers(profile) or not worth(rows, others):
        return []
    places = library('sites', source, name)
    if not places or len(places) > most:
        return []
    with tempfile.TemporaryDirectory(prefix='decomp-fences-') as folder:
        dumps = Dumps(profile, header, name, folder)
        base = dumps.of(source)
        if base is None:
            return []

        def probe(site):
            fenced = library('apply', source, name, [[site, 1]])
            return fenced and dumps.of(fenced)
        pool, probes = ThreadPoolExecutor(JOBS), []
        try:
            for site, read in enumerate(pool.map(probe, range(len(places)))):
                check()
                if read:
                    probes.append([site, *read])
        finally:
            pool.shutdown(cancel_futures=True)
    answer = library('solve', name, base, [list(row) for row in rows], probes, limit)
    if answer is None:
        return []
    children = (library('apply', source, name, depths) for _, depths in answer[4])
    return [(FAMILY, child) for child in dict.fromkeys(children) if child and child != source]


def fences(source, name) -> list[tuple[str, str]]:
    """[(family, child)] with one more fence at one place, one deep and three deep: what is left when a row hangs on a value
    the replay does not see (a block-local one, a reload)."""
    places = library('sites', source, name) or []
    children = (library('apply', source, name, [[site, depth]]) for site in range(min(len(places), PLACES)) for depth in (1, 3))
    return [(SINGLE, child) for child in dict.fromkeys(children) if child and child != source]


def safe(source, name, header, profile, rows, limit=PLANS, others=OTHER_ROWS, most=PLACES,
         check=lambda: None) -> list[tuple[str, str]]:
    """`variants` for a search: one more lead, so a compiler that isn't installed or an odd dump ends nothing. What `check`
    raises does end the search."""
    ended = False

    def asked():
        nonlocal ended
        ended = True
        check()
        ended = False
    try:
        return variants(source, name, header, profile, rows, limit, others, most, asked)
    except Exception:  # noqa: BLE001
        if ended:
            raise
        logging.getLogger('decompdecomp').info('no fence plans for %s', name, exc_info=True)
        return []


def profile_of(net, proj, fn) -> dict:
    from ..project import compiler_for
    profile = dict(compiler_for(net.cfg(proj), fn['vram'], fn))
    if isinstance(profile.get('flags'), str):
        profile['flags'] = profile['flags'].split()
    return profile


def measured(net, proj, fn, source) -> list[tuple[str, str]]:
    """`variants` for a caller without the diff of `source`: made here, by the compile the judge keeps anyway."""
    from .repair_generation import wanted
    try:
        if proj['arch'] != 'arm' or not wanted(FAMILY) or not covers(profile := profile_of(net, proj, fn)):
            return []
        header = (net._context(proj['id'], fn['unit']) or {'header': ''})['header']
        result = net._compile(proj, header, source, fn)
        candidate, verdict, _ = net._evaluate(fn, proj, result.obj) if result.ok else (None, None, None)
        rows = net._score_candidate(fn, proj, candidate, verdict).rows if candidate is not None else ()
    except Exception:  # noqa: BLE001 - as in `safe`
        logging.getLogger('decompdecomp').info('fence plans had no diff for %s', fn['name'], exc_info=True)
        return []
    return safe(source, fn['name'], header, profile, rows)
