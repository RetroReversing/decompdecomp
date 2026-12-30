"""A machine-made source that does something else than the best it would replace is not saved as the best.

Autopilot keeps what the judge scores lower, and a lower score is not the same program: of the best attempts its fits saved
from drafts that behaved like the target, most did not (another variable stored, a look-alike's offsets and constants, a
call or an argument gone). Every later step and every agent then started from that C. So before a machine worker's source
replaces a best, both are compared with the target (`refusal`):

- where the processor has an interpreter (arch/mips_run.py), the target, the best and the source run on the same made-up
  inputs: the source may not differ from the target on more of them than the best does;
- where that gives no verdict (an instruction it can't follow, no interpreter for the processor), their listings are
  counted: the source may not be further from the target's calls, stores and unaligned copies than the best is. Unaligned
  copies are counted after the inputs too: one into the frame may not show on them.

Matches are never affected, and a refused source is still an attempt in the function's history: the search that made it goes
on from it as before. Models' and the user's own submissions are theirs and are saved as they were.

ROM mode. A project's build can't compile a second source beside the one on disk, so project mode has no check (ROADMAP).
"""
from __future__ import annotations

import json
import logging
import re
import time

from .. import arch as processors
from .. import elfobj
from ..network import NetworkError
from ..project import compiler_for

SEEDS = 24
SECONDS = 3.0     # for one judgement: past it, fewer inputs
ENOUGH = 6        # inputs a judgement needs before it says "the same"
_log = logging.getLogger('decompdecomp')


def refusal(net, proj, fn, best: str, source: str) -> str | None:
    """Why `source` must not replace `best` as this function's best attempt, or None."""
    reader = processors.get(proj['arch'])
    if not fn['target'] or fn['vram'] is None or reader.listing_effects is None:
        return None
    try:
        context = net._context(proj['id'], fn['unit'])
        made = [net._compile(proj, context['header'], text, fn) for text in (best, source)]
    except NetworkError:
        return None
    if not all(result.ok and result.obj for result in made):
        return None  # (a best that no longer builds is replaced by anything that does)
    had, new = (result.obj for result in made)
    if reader.interpreter is not None:
        verdict = behaviour(net, proj, fn, reader, had, new, best, source)
        if verdict:
            return verdict
        if verdict == '':  # (no further from the target on the inputs; a copy gone from the frame may not show there)
            return further(net, proj, fn, reader, had, new, only='unaligned')
    return further(net, proj, fn, reader, had, new)


def behaviour(net, proj, fn, reader, had: bytes, new: bytes, best: str, source: str) -> str | None:
    """What `new` does that the target and `had` don't; '' when it is no worse; None when they can't be run."""
    run, difference, load = reader.interpreter.run, reader.interpreter.difference, reader.load_compiled
    symbols, cfg = net.symbols(proj['id']), net.cfg(proj)
    gp = cfg.get('gp') or 0
    big = bool(proj['big_endian'])
    console = net.console(proj)
    registers = 8 if '-mabi=eabi' in (console.as_flags or ()) else 4
    arities = _arities(best, symbols.resolve)
    returns = _returns(best, fn['name'])
    volatile = 'volatile' in best or 'volatile' in source
    read = net.reader(proj, fn)

    def rom(address, size):
        try:
            return read(address, size)
        except (NetworkError, OSError):
            return None

    def arity(callee):
        return arities.get(callee, 4)

    try:
        code = fn['target']
        words = [int.from_bytes(code[i:i + 4], 'big' if big else 'little') for i in range(0, len(code) - 3, 4)]
        target = reader.interpreter.Program(words, fn['vram'], big, gp=gp)
        candidate = load(new, fn['name'], fn['vram'], symbols.resolve, gp)
        parent = load(had, fn['name'], fn['vram'], symbols.resolve, gp)

        def once(program, seed):
            return run(program, seed, arity, register_args=registers, rom=rom, volatile=volatile)

        ends = time.monotonic() + SECONDS
        targets, wrong, found = [], 0, None
        for seed in range(SEEDS):
            targets.append(once(target, seed))
            what = difference(targets[seed], once(candidate, seed), returns)
            if what:
                wrong, found = wrong + 1, found or what
            if time.monotonic() > ends:
                break
        tried = len(targets)
        if not found:
            return '' if tried >= ENOUGH else None
        ends = time.monotonic() + SECONDS
        had_wrong = 0
        for seed in range(tried):
            had_wrong += bool(difference(targets[seed], once(parent, seed), returns))
            if had_wrong >= wrong:
                return ''  # (the best is as far from the target as this is)
            if time.monotonic() > ends:
                if seed + 1 < ENOUGH:
                    return None
                return '' if had_wrong else f'does something else than the target ({found})'
        return f'does something else than the target ({found}; {wrong} of {tried} inputs, the best {had_wrong})'
    except reader.interpreter.Unsupported:
        return None
    except Exception:  # noqa: BLE001 - a fault here must not cost the attempt: it is no verdict
        _log.warning('behaviour check of %s', fn['name'], exc_info=True)
        return None


def further(net, proj, fn, reader, had: bytes, new: bytes, only: str | None = None) -> str | None:
    """What `new`'s listing has further from the target's than `had`'s does, or None. `only`: in that category alone."""
    symbols = net.symbols(proj['id'])
    big = bool(proj['big_endian'])

    def name_of(name):
        if isinstance(name, int):
            return name
        found = symbols.resolve(name)
        return name if found is None else found

    def counted(code, refs):
        return reader.listing_effects(code, refs, name_of, big, fn['vram'])

    try:
        wanted = counted(fn['target'], {int(r[0]): (int(r[1]), int(r[2]), 0)
                                        for r in json.loads(fn['relocs'] or '[]') if len(r) >= 3})
        compiled = [elfobj.extract_function(obj, fn['name']) for obj in (had, new)]
        if None in compiled:
            return None
        before, after = (counted(found.code, {r.offset: (r.type, r.symbol, r.addend) for r in found.relocs})
                         for found in compiled)
    except Exception:  # noqa: BLE001 - no verdict
        _log.warning('listing check of %s', fn['name'], exc_info=True)
        return None
    totals = distances(wanted, before, after)
    worse = sorted(category for category, (was, now) in totals.items() if now > was and only in (None, category))
    return f"is further from the target's {', '.join(worse)}" if worse else None


def distances(wanted, before, after) -> dict:
    """{category: (how far the best is from the target's counts, how far the source is)}."""
    totals: dict = {}
    for key in set(wanted) | set(before) | set(after):
        was, now = totals.get(key[0], (0, 0))
        totals[key[0]] = was + abs(before[key] - wanted[key]), now + abs(after[key] - wanted[key])
    return totals


def _arities(source: str, resolve) -> dict:
    """How many arguments `source` passes each function it calls, by the callee's address (the fewest of its calls)."""
    text = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"', ' ', source, flags=re.S)
    out: dict = {}
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', text):
        name = m[1]
        if name in ('if', 'while', 'for', 'switch', 'return', 'sizeof') or name.startswith('M2C'):
            continue
        line = text[text.rfind('\n', 0, m.start()) + 1:m.start()]
        if line.strip() and line == line.lstrip() and re.match(r'^[A-Za-z_][\w\s*?]*$', line):
            continue  # (a declaration or a definition, not a call)
        depth, k, commas, some = 1, m.end(), 0, False
        while k < len(text) and depth:
            c = text[k]
            depth += (c in '([{') - (c in ')]}')
            commas += c == ',' and depth == 1
            some = some or bool(depth) and not c.isspace()
            k += 1
        address = resolve(name)
        if address is not None:
            count = commas + 1 if some else 0
            out[address] = min(count, out.get(address, count))
    return out


def _returns(source: str, name: str) -> str | None:
    """The function's result as the source declares it, for `difference`: None when void."""
    found = re.search(r'^[ \t]*((?:[A-Za-z_]\w*[ \t\n*]+)+)' + re.escape(name) + r'\s*\(', source, flags=re.M)
    if found is None:
        return 'int'
    words = found[1].split()
    if '*' in found[1]:
        return 'int'
    for word in words:
        if word == 'void':
            return None
        if word in ('f32', 'float'):
            return 'float'
        if word in ('f64', 'double'):
            return 'double'
        if word in ('s16', 'u16', 'short'):
            return 'short'
        if word in ('s8', 'u8', 'char'):
            return 'char'
    return 'int'


def checked(net, fn, agent, score, source: str) -> str | None:
    """For the recorder (engine/judging.py): the best that `source`, at `score`, does something else than and so must not
    replace, or None (it may)."""
    from ..network import MACHINE_AGENTS
    if not score or agent.name not in MACHINE_AGENTS:
        return None
    store = net.project_store(fn['project_id'])
    row = store.one('SELECT * FROM functions WHERE id=?', fn['id'])
    if (row is None or row['status'] != 'open' or not row['best_source'] or row['best_score'] is None
            or score >= row['best_score'] or row['best_source'] == source):
        return None
    proj = store.one('SELECT * FROM projects WHERE id=?', row['project_id'])
    if not net.is_rom(proj):
        return None
    cfg = net.cfg(proj)
    if not cfg.get('compiler') or compiler_for(cfg, row['vram'], row).get('cmd'):
        return None
    why = refusal(net, proj, row, row['best_source'], source)
    if why is None:
        return None
    _log.info('not saved as best: %s at %s %s; the best at %s stays', row['name'], score, why, row['best_score'])
    return row['best_source']
