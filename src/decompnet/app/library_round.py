"""The autopilot's saved-source pass gives a near-miss it has not seen yet a short run of the repair library.

An agent's new best was only searched when the Deep Permuter next came to the function, which can be never: one of 75
instructions was left at 560 by an agent, three address probes later still 560, while the pinned library made one child
of it (`parameter_copy_drop`) that was exact, found by hand after four agents had spent thirty compiles.

This is `prove_chain.chain` with a small cap, inside the pass that already holds the function (as
store_order_autopilot.py): a child of every family first, up to `STEPS` improving steps, `ALLOWANCE` judged children.
What it judges goes through the search's own judge, so an improvement is saved as any other and a child tried before
costs no compile. ROM projects only, like `prove_chain`, whose judge worker is. A saved C is
run once for the same build inputs; a source the run itself saved is not run again.

Every function of the pass that reaches the round is counted (`tally`): why it was skipped, or that it ran. The run's end
says the counts once and keeps them with its summary. Nothing said that for five weeks, while an earlier step raised for
every function and no live run ever got here (#10794)."""
import logging
import threading

from ..project import compiler_for
from ..repair_feedback import trial as repair_trial
from . import deep_permuter, prove_chain, store_order_climb

CLOSE = 1000  # the saved score above which other work comes first
SIZE = 400  # instructions: proposals take minutes on much larger functions
STEPS = 4
ALLOWANCE = 160
SPARE = 300  # a first round is never cut (prove_chain.first_round): room for the families past the cap
MINUTES = 5
SIGNATURE = 'library-round-v1:'


_counting = threading.Lock()


def tally(state, reason):
    """Count one function of the pass under `reason` in the Autopilot run's state."""
    if state is None:
        return
    with _counting:
        # replaced whole, never changed: the worker's status thread writes the state out meanwhile
        counts = state.get('library_round') or {}
        state['library_round'] = {**counts, reason: counts.get(reason, 0) + 1}


def summary(counts) -> str:
    return ', '.join(f'{number:,} {reason}' for reason, number in sorted((counts or {}).items(), key=lambda item: -item[1]))


def skip_reason(net, proj, fn) -> str | None:
    """Why the round is not for this function, or None."""
    if not net.is_rom(proj) or proj['slug'] in net.links:
        return "skipped: the project is judged elsewhere (project mode or a friend's room)"
    if fn['status'] != 'open':
        return 'skipped: no longer open'
    if not fn['best_source'] or not fn['best_score']:
        return 'skipped: no saved C with a score'
    if fn['best_score'] > CLOSE:
        return f'skipped: score over {CLOSE}'
    if (fn['n_insns'] or 0) > SIZE:
        return f'skipped: over {SIZE} instructions'
    return None


def eligible(net, proj, fn) -> bool:
    return skip_reason(net, proj, fn) is None


def run(net, agent, proj, fn) -> bool:
    """True on a match."""
    state = net.autopilots.get(proj['slug'])
    if reason := skip_reason(net, proj, fn):
        tally(state, reason)
        return False
    source = fn['best_source']
    if store_order_climb._read(net, proj, fn, SIGNATURE + store_order_climb._scope(net, fn, source)) is not None:
        tally(state, 'skipped: already run on this C')
        return False
    stop = (state or {}).get('stop')

    class Log:
        def __call__(self, text):
            logging.getLogger('decompdecomp').info('autopilot library round: %s', text)

        def progress(self, value):
            pass

        def check_cancel(self):
            if stop and stop.is_set():
                raise deep_permuter.SearchLimit('Stopped')
    search = deep_permuter.Search(net, MINUTES, ALLOWANCE + SPARE, Log(), fn)
    lowest = fn['best_score']
    families = {}  # child -> the family that wrote it, for the trial's record

    def score(sources):
        nonlocal lowest
        if lowest == 0:
            # The chain goes on through its batches after a match, and judging anything more for a function that is no
            # longer open raises: the run then counted the match as a failure.
            return [None] * len(sources)
        found = []
        for text in sources:
            search.check()
            if text == source:
                value = fn['best_score']
            else:
                with repair_trial({'kind': 'deep local repair', 'family': families.get(text, 'library_round')}):
                    value = search._score(agent, proj, fn, text, lowest, None)
            found.append(value)
            if value is not None and value < lowest:
                lowest = value
            if value == 0:
                break  # (exact: the rest of the batch needs no compile)
        return found + [None] * (len(sources) - len(found))

    flags = compiler_for(net.cfg(proj), fn['vram'], fn).get('flags') or []
    library = prove_chain.generator(net, proj, fn, flags.split() if isinstance(flags, str) else flags)

    def generate(text):
        children = library(text)
        for family, child in children:
            families.setdefault(child, family)
        return children

    try:
        final, best, taken, _ = prove_chain.chain(source, generate, score, steps=STEPS, check=search.check,
                                                  max_judged=ALLOWANCE, look=0)
    except deep_permuter.SearchLimit:
        if stop and stop.is_set():
            raise
        final, best, taken = source, lowest, []  # (out of time: what it found is saved, and it is not run again)
    record = {'score': best, 'from': fn['best_score'], 'steps': [family for family, *_ in taken], 'compiles': search.tested}
    for text in {source, final}:
        store_order_climb._write(net, proj, fn, SIGNATURE + store_order_climb._scope(net, fn, text), 'ran', record,
                                 'library round')
    tally(state, 'ran')
    if best == 0:
        tally(state, 'of them matched')
    return best == 0
