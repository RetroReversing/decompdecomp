"""The right instructions in the wrong registers, brought to a match: a search for what no improving step leads to.

`prove_chain` and the Deep Permuter take a repair when the score falls. A Game Boy Advance function whose handle resolve is
spelled another way than the game's has the wrong loads in the wrong order, and the spelling that puts them right moves every
register after it, so it scores far worse until the registers are settled too: 35 -> 4665 -> 0, 75 -> 160 -> 25 -> 0,
615 -> 615 -> 0 were the ways to three matches, and the greedy chain spent its 400 judged children and stayed at 35, 75 and 250.

So here a child is ranked by the rows that are not a register's (`fence_plans.other_rows`), not by its score:
1. every spelling (`FORMS`) of the source, and of the source after each repair that only prepares one (`PREPARE`);
2. for the `STARTS` with the fewest such rows, the fence depths solved from the compiler's allocation table (`fence_plans`);
3. from the best `CLIMBERS` of those, one more fence at a time.
It ends at the first exact match. At most `JUDGED` sources are judged, each like any other child; the pieces that decide
what the C may become are the repair library's. Asked only when a spelling has a child, so other functions pay for one look."""
from __future__ import annotations

from . import fence_plans

FORMS = ('thumb_handle_resolve_forms', 'thumb_handle_resolve_forms_one', 'resolve_dead_test_shared_addresses')
PREPARE = ('thumb_member_halfword_store_fenced_address', 'thumb_flag_bit_flip_staged_byte', 'thumb_copied_originals_swap_values',
           'thumb_shifted_pair_call_arguments_halfword_locals', 'indexed_slot_shared_locals', 'thumb_tested_member_own_local',
           'copied_original_overwritten')
# the body written from the target's listing, a local for each register: no reader's C, so asked only when nothing else is exact
WRITTEN_OUT = ('thumb_register_transcription', 'thumb_register_transcription_loose')
# Every match so far came from the first plans, so only a small function (about 120 instructions) is planned again. The first
# look goes up to `WRITTEN_ROWS` instructions, 40 to 75 seconds of compiles: 226, 338 and 354 instructions went to 0 in it (602
# took over 100 seconds a look and stopped at 2575). Its other rows say nothing (0 to 64 where it became exact, 1 to 63 where it did
# not): many follow from the registers.
WRITTEN_ROWS = 400
WRITTEN_FIRST = 640  # the library's own cap
WRITTEN_PLACES = 240
FAMILIES = (*FORMS, *PREPARE, *fence_plans.FAMILIES)
PREPARED = 3  # children of one preparing repair
STARTS = 6
CLIMBERS = 2
CLIMBS = 2
JUDGED = 300
OTHERS = 16  # rows of a start that are no register's, more than `fence_plans` asks of a source on its own: some follow from it
BATCH = 24  # judged together; the first exact match ends the search


def search(source, of, judge, plans, fences, limit=JUDGED):
    """(the families applied, joined by `+`; C; score; judged) of the best source found, or (None, None, None, judged)
    when none beats `source`. `of(source, family) -> [child]`; `judge([sources]) -> [(score or None, rows)]`;
    `plans(source, rows) -> [(family, child)]`; `fences(source) -> [(family, child)]`, one fence each."""
    known = {}

    def measure(sources):
        fresh = [one for one in dict.fromkeys(sources) if one not in known][:max(0, limit - len(known))]
        for at in range(0, len(fresh), BATCH):
            batch = fresh[at:at + BATCH]
            known.update(zip(batch, judge(batch), strict=True))
            if any(known[one][0] == 0 for one in batch):
                break
        return [one for one in dict.fromkeys(sources) if one in known and known[one][0] is not None]

    def best(sources):
        return min(sources, key=lambda one: known[one][0], default=None)

    found = {source: ()}
    prepared = [(family, child) for family in PREPARE for child in of(source, family)[:PREPARED]]
    for path, parent in [((), source), *(((family,), child) for family, child in prepared)]:
        found.setdefault(parent, path)
        for family in FORMS:
            for child in of(parent, family):
                found.setdefault(child, (*path, family))
    if len(found) == 1 + len({child for _, child in prepared}):  # no spelling: nothing to settle
        return None, None, None, 0
    # a preparing repair and the spellings after it are the rarer lead: judged before a cap could cut them
    judged = measure([source, *sorted(found, key=lambda one: not (found[one] and found[one][0] in PREPARE))])
    if source not in known or known[source][0] is None:
        return None, None, None, len(known)
    top = best(judged)
    if known[top][0]:
        outputs = {}
        for one in sorted(judged, key=lambda one: (fence_plans.other_rows(known[one][1]), known[one][0])):
            outputs.setdefault(tuple(map(tuple, known[one][1])), one)
        ends = []
        for start in list(outputs.values())[:STARTS]:
            end = _planned(start, found, known, measure, best, plans)
            ends.append(end)
            if not known[end][0]:
                break
        # the lowest end is not always the one a last fence finishes: 15 stayed where another way's 25 went to 0
        for end in sorted(dict.fromkeys(ends), key=lambda one: known[one][0])[:CLIMBERS]:
            top = best([top, _climbed(end, found, known, measure, best, plans, fences)])
            if not known[top][0]:
                break
    if known[top][0] >= known[source][0]:
        return None, None, None, len(known)
    return '+'.join(found[top]), top, known[top][0], len(known)


def written_out(source, of, judge, plans, rounds=3):
    """`search`'s answer for the target's listing written as C (`WRITTEN_OUT`): the first child of each family, with fence
    plans (`plans(source, rows, most)`, for a source with at most that many places). Only an exact one counts, because its C
    is a last resort."""
    judged = 0
    for family in WRITTEN_OUT:
        for current in of(source, family)[:1]:
            path = [family]
            (score, rows), = judge([current])
            judged += 1
            for most in (WRITTEN_FIRST, *[WRITTEN_PLACES] * (rounds - 1)):
                if not score or len(rows) > WRITTEN_ROWS:
                    break
                children = plans(current, rows, most)
                found = judge([child for _, child in children]) if children else []
                judged += len(found)
                better = min((k for k in range(len(found)) if found[k][0] is not None), key=lambda k: found[k][0], default=None)
                if better is None or found[better][0] >= score:
                    break
                (score, rows), (step, current) = found[better], children[better]
                path.append(step)
            if score == 0:
                return '+'.join(path), current, 0, judged
    return None, None, None, judged


def _climbed(end, found, known, measure, best, plans, fences):
    """`end` with one more fence at a time, each step's plans solved again."""
    for _ in range(CLIMBS):
        if not known[end][0]:
            break
        fenced = fences(end)
        for family, child in fenced:
            found.setdefault(child, (*found[end], family))
        better = best(measure([child for _, child in fenced]))
        if better is None or known[better][0] >= known[end][0]:
            break
        end = _planned(better, found, known, measure, best, plans)
    return end


def _planned(start, found, known, measure, best, plans, rounds=2):
    """The best source the fence plans lead to from `start`, `start` itself when none is better."""
    for _ in range(rounds):
        if not known[start][0]:
            break
        children = plans(start, known[start][1])
        for family, child in children:
            found.setdefault(child, (*found[start], family))
        better = best(measure([child for _, child in children]))
        if better is None or known[better][0] >= known[start][0]:
            break
        start = better
    return start


class Settler:
    """`search` and `written_out` for one function: `of(source, family) -> [child]`, `judge([sources]) -> [(score, rows)]`,
    `check()` raises when the caller's time is up or it was stopped."""

    def __init__(self, of, judge, name, header, profile, check=lambda: None):
        self.of, self.judge, self.name, self.header, self.profile, self.check = of, judge, name, header, profile, check

    def plans(self, source, rows, others=OTHERS, **more):
        return fence_plans.safe(source, self.name, self.header, self.profile, rows, others=others, check=self.check, **more)

    def __call__(self, source):
        return search(source, self.of, self.judge, self.plans, lambda one: fence_plans.fences(one, self.name))

    def written_out(self, source):
        return written_out(source, self.of, self.judge,
                           lambda one, rows, most: self.plans(one, rows, others=len(rows), most=most))


def settler(net, proj, fn, generate, judge, check=lambda: None):
    """The `Settler` of one function of a project, as prove_chain.settled_chain asks it, or None where the compiler's
    allocator is not one `fence_plans` replays. `generate(source) -> [(family, child)]` (prove_chain.generator)."""
    from .repair_follow import generator
    if proj['arch'] != 'arm' or not fence_plans.covers(profile := fence_plans.profile_of(net, proj, fn)):
        return None
    header = (net._context(proj['id'], fn['unit']) or {'header': ''})['header']
    return Settler(generator(generate, fn['name']), judge, fn['name'], header, profile, check)
