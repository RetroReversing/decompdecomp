"""A machine-made source that does something else than the best it would replace is not saved as the best.

Autopilot keeps what the judge scores lower, and a lower score is not the same program: of the best attempts its fits saved
from drafts that behaved like the target, most did not (another variable stored, a look-alike's offsets and constants, a
call or an argument gone). Every later step and every agent then started from that C. So before a machine worker's source
replaces a best, both are compared with the target (`refusal`):

- where the console's code is run (`Console.runs_code`, arch/mips_run.py), the target, the best and the source run on
  the same made-up inputs: the source may not differ from the target on more of them than the best does, nor in every
  place the best does and in others besides (a best already wrong on every input still protects what it gets right);
- where that gives no verdict (an instruction it can't follow, data nothing places, a console that isn't run), their
  listings are counted: the source may not be further from the target's calls, stores and unaligned copies than the best
  is. Unaligned copies are counted after the inputs too: one into the frame may not show on them;
- after either, on MIPS where the code is run, their call sites are read (`dropped_arguments`): the source may not leave
  out an argument the target certainly passes and the best passes. The run can't tell, since a callee it can't see
  into reads as many arguments as the best hands it, and a counted listing sees the call and not what it takes.

A fault in any of this is no verdict: the attempt is recorded and the search goes on.

Where there is no best to protect (none yet, or one that no longer compiles) the machine draft stands for it, but only
while the draft does what the target does on every input: a wrong draft protects nothing, and then anything may.

Matches are never affected, and a refused source is still an attempt in the function's history: the search that made it goes
on from it as before. Models' and the user's own submissions are theirs and are saved as they were.

ROM mode on MIPS. A project's build can't compile a second source beside the one on disk, so project mode has no check
(ROADMAP).
"""
from __future__ import annotations

import functools
import json
import logging
import re

from .. import arch as processors
from .. import elfobj
from ..network import AmbiguousRead
from ..project import compiler_for
from .function_names import canonical_source

SEEDS = 200       # (at 24, most wrong sources that passed differed on a few inputs in a hundred)
STEPS = 300_000   # instructions of the target and the source for one judgement: past them, fewer inputs
ENOUGH = 6        # inputs a judgement needs before it says "the same"
_log = logging.getLogger('decompdecomp')


def _no_verdict(check):
    """No fault in the check may cost an attempt, fail a save or stop a search: it is logged, and there is no verdict."""
    @functools.wraps(check)
    def guarded(*args, **kw):
        try:
            return check(*args, **kw)
        except Exception:  # noqa: BLE001
            _log.warning('%s', check.__name__, exc_info=True)
            return None
    return guarded


@_no_verdict
def refusal(net, proj, fn, best: str | None, source: str) -> str | None:
    """Why `source` must not replace `best` as this function's best attempt, or None. `best`: None when it has none."""
    reader = processors.get(proj['arch'])
    if not fn['target'] or fn['vram'] is None or reader.listing_effects is None or not net.is_rom(proj):
        return None
    cfg = net.cfg(proj)
    if not cfg.get('compiler') or compiler_for(cfg, fn['vram'], fn).get('cmd'):
        return None

    def compiled(text):
        result = net._compile(proj, context['header'], canonical_source(fn, text), fn)
        return result.obj if result.ok else None

    runs = reader.interpreter is not None and net.console(proj).runs_code
    context = net._context(proj['id'], fn['unit'])
    new = compiled(source)
    if not new:
        return None
    had = compiled(best) if best else None
    if not had:  # (the machine draft stands in, where it does what the target does)
        draft = fn['seed']
        if not draft or draft in (best, source) or not runs or not (had := compiled(draft)):
            return None
        verdict = behaviour(net, proj, fn, reader, had, new, draft, source, only_right=True)
        if verdict is None:
            return None
        return verdict or dropped_arguments(net, proj, fn, reader, had, new, draft, source)
    if runs:
        verdict = behaviour(net, proj, fn, reader, had, new, best, source)
        if verdict:
            return verdict
        if verdict == '':  # (no further from the target on the inputs; a copy gone from the frame may not show there)
            return (further(net, proj, fn, reader, had, new, only='unaligned')
                    or dropped_arguments(net, proj, fn, reader, had, new, best, source))
    return further(net, proj, fn, reader, had, new) or (
        dropped_arguments(net, proj, fn, reader, had, new, best, source) if runs else None)


@_no_verdict
def behaviour(net, proj, fn, reader, had: bytes, new: bytes, best: str, source: str,
              only_right: bool = False) -> str | None:
    """What `new` does that the target and `had` don't; '' when it is no worse; None when they can't be run.
    `only_right`: '' unless `had` does what the target does on every input tried."""
    run, difference, load = reader.interpreter.run, reader.interpreter.difference, reader.load_compiled
    symbols, console = net.symbols(proj['id']), net.console(proj)
    gp = net.cfg(proj).get('gp') or 0
    big = bool(proj['big_endian'])
    arities = _arities(best, symbols.resolve)
    returns = _returns(best, fn['name'])
    read = net.reader(proj, fn)
    own_image = getattr(read, 'own_image', None)  # (constants no segment maps, loaded with the code: as the judge)

    @functools.lru_cache(maxsize=1 << 10)
    def rom(address, size):
        try:
            got = read(address, size)
        except AmbiguousRead:
            got = None
        return got if got is not None or own_image is None else own_image(address, size)

    try:
        code = fn['target']
        words = [int.from_bytes(code[i:i + 4], 'big' if big else 'little') for i in range(0, len(code) - 3, 4)]
        addresses = {r[0] // 4: r[2] for r in json.loads(fn['relocs'] or '[]') if len(r) >= 3 and r[1] != 4}
        target = reader.interpreter.Program(words, fn['vram'], big, gp=gp)
        game = words, addresses, rom
        # what the target loads as a float is one value to a source that reads it as an integer too
        fixed = {address + n: byte for i, address in addresses.items() if i < len(words) and words[i] >> 26 in (49, 53)
                 for n, byte in enumerate(rom(address, 8 if words[i] >> 26 == 53 else 4) or b'')}
        candidate = load(new, fn['name'], fn['vram'], symbols.resolve, gp, game)
        parent = load(had, fn['name'], fn['vram'], symbols.resolve, gp, game)
        limit = max(reader.interpreter.STEPS, 4 * len(words))  # (a longer build of a long function is no endless loop)

        def arity(callee):
            return arities.get(callee, 4)

        def once(program, seed):
            return run(program, seed, arity, rom=rom, devices=console.device_ranges, fixed=fixed, limit=limit)

        targets, made, wrong, found, steps = [], [], 0, None, 0
        for seed in range(SEEDS):
            targets.append(once(target, seed))
            made.append(once(candidate, seed))
            what = difference(targets[seed], made[seed], returns)
            if what:
                wrong, found = wrong + 1, found or what
            # counted, not timed: a loaded computer must come to the same verdict
            steps += targets[seed].steps + made[seed].steps
            if steps > STEPS and seed + 1 >= ENOUGH:
                break
        tried = len(targets)
        if not found:
            return '' if tried >= ENOUGH else None
        differences = reader.interpreter.differences
        # `more`: the first place only the source is wrong, while it is wrong wherever the best is
        had_wrong, everywhere, more = 0, True, None
        for seed in range(tried):
            had = once(parent, seed)
            had_wrong += bool(difference(targets[seed], had, returns))
            if only_right:
                if had_wrong:
                    return ''  # (no draft to hold on to)
                continue
            was, now = differences(targets[seed], had, returns), differences(targets[seed], made[seed], returns)
            everywhere = everywhere and was <= now
            more = more or (difference(targets[seed], made[seed], returns) if now - was else None)
        if had_wrong >= wrong and not (everywhere and more):
            return ''  # (the best is as far from the target as this is)
        return f'does something else than the target ({found}; {wrong} of {tried} inputs, the best {had_wrong})'
    except reader.interpreter.Unsupported:
        return None


@_no_verdict
def further(net, proj, fn, reader, had: bytes, new: bytes, only: str | None = None) -> str | None:
    """What `new`'s listing has further from the target's than `had`'s does, or None. `only`: in that category alone."""
    symbols, console = net.symbols(proj['id']), net.console(proj)
    big = bool(proj['big_endian'])

    def name_of(name):
        if isinstance(name, int):
            return name
        name = console.overlay_binding(name)
        found = symbols.resolve(name)
        return name if found is None else found

    def counted(function):
        return reader.listing_effects(function.code, {r.offset: (r.type, r.symbol, r.addend) for r in function.relocs},
                                      name_of, big, fn['vram'])

    # both sides by symbol and addend, so that an overlay's records, which have no address yet, compare too
    compiled = [elfobj.extract_function(obj, fn['name']) for obj in (had, new)]
    if None in compiled:
        return None
    wanted, before, after = map(counted, [console.target_object(dict(fn), net.cfg(proj), symbols), *compiled])
    totals = distances(wanted, before, after)
    worse = sorted(category for category, (was, now) in totals.items() if now > was and only in (None, category))
    return f"is further from the target's {', '.join(worse)}" if worse else None


@_no_verdict
def dropped_arguments(net, proj, fn, reader, had: bytes, new: bytes, best: str, source: str) -> str | None:
    """What `new` no longer passes a function that the target certainly passes and `had` does, or None."""
    symbols, console = net.symbols(proj['id']), net.console(proj)
    big = bool(proj['big_endian'])

    def sites(function):
        words = [int.from_bytes(function.code[i:i + 4], 'big' if big else 'little')
                 for i in range(0, len(function.code) - 3, 4)]
        callees, jumps = {}, {}
        relocs = {r.offset // 4: r for r in function.relocs if r.type == 4}
        for i, word in enumerate(words):
            op, reloc = word >> 26, relocs.get(i)
            if op == 3 and reloc:
                address = symbols.resolve(console.overlay_binding(reloc.symbol))
                callees[i] = reloc.symbol if address is None else address + 4 * reloc.addend
            elif op == 0 and word & 63 == 9:
                callees[i] = 'indirect'
            elif op == 2:  # (a jump within the function; to anywhere else it is a tail call)
                inside = reloc is None or reloc.symbol in (fn['name'], '.text')
                index = reloc.addend if reloc else (word & 0x3FFFFFF) - (fn['vram'] >> 2 & 0x3FFFFFF)
                if inside and 0 <= index < len(words):
                    jumps[i] = index
                elif reloc:
                    callees[i] = symbols.resolve(reloc.symbol) or reloc.symbol
        return words, jumps, callees

    compiled = [elfobj.extract_function(obj, fn['name']) for obj in (had, new)]
    if None in compiled:
        return None
    wanted = reader.call_arguments.passed(*sites(console.target_object(dict(fn), net.cfg(proj), symbols)))
    if wanted is None:
        return None

    def passes(function, text):
        """What a source passes each callee at each call: the more of what it writes and what its code sets up (one
        64-bit argument is written once and takes two slots; a pointer call has only its code)."""
        found = reader.call_arguments.unread(*sites(function))
        if found is None:
            return None
        written = _arities(text, symbols.resolve)
        return {callee: [max(count, written.get(callee, 0)) for count in counts] for callee, counts in found.items()}

    before, after = passes(compiled[0], best), passes(compiled[1], source)
    if before is None or after is None:
        return None
    for callee, target in sorted(wanted.items(), key=str):
        if callee not in before or callee not in after:
            continue
        was, now = before[callee], after[callee]
        # Call by call where all three call it as often (fewest first: blocks may be laid out in another order), so
        # one call that lost an argument does not hide behind another of the same callee that passes more. Where a
        # call was merged or copied they don't pair, and only the most passed at any call is compared.
        if not len(target) == len(was) == len(now):
            target, was, now = target[-1:], was[-1:], now[-1:]
        for count, had, has in zip(target, was, now):
            if has < min(count, had):
                return (f'passes a function it calls {has} arguments, where the target passes at least {count} '
                        f'and the best {had}')
    return None


def distances(wanted, before, after) -> dict:
    """{category: (how far the best is from the target's counts, how far the source is)}."""
    totals: dict = {}
    for key in set(wanted) | set(before) | set(after):
        was, now = totals.get(key[0], (0, 0))
        totals[key[0]] = was + abs(before[key] - wanted[key]), now + abs(after[key] - wanted[key])
    return totals


def _code(source: str) -> str:
    """`source` without its comments, strings and attributes."""
    return re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|__attribute__\s*\(\((?:[^()]|\([^()]*\))*\)\)', ' ',
                  source, flags=re.S)


def _arities(source: str, resolve) -> dict:
    """How many arguments `source` passes each function it calls, by the callee's address (the fewest of its calls)."""
    text = _code(source)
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
    found = re.search(r'^[ \t]*((?:[A-Za-z_]\w*[ \t\n*]+)+)' + re.escape(name) + r'\s*\(', _code(source), flags=re.M)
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


@_no_verdict
def checked(net, fn, agent, score, source: str) -> str | None:
    """For the recorder (engine/judging.py): the best that `source`, at `score`, does something else than and so must not
    replace ('' for a function that has none and gets none), or None (it may)."""
    from ..network import MACHINE_AGENTS
    if not score or agent.name not in MACHINE_AGENTS:
        return None
    store = net.project_store(fn['project_id'])
    row = store.one('SELECT * FROM functions WHERE id=?', fn['id'])
    if row is None or row['status'] != 'open' or row['best_source'] == source:
        return None
    best = row['best_source']
    if best and (row['best_score'] is None or score >= row['best_score']):
        return None
    proj = store.one('SELECT * FROM projects WHERE id=?', row['project_id'])
    why = refusal(net, proj, row, best, source)
    if why is None:
        return None
    _log.info('not saved as best: %s at %s %s; the best at %s stays', row['name'], score, why, row['best_score'])
    return best or ''
