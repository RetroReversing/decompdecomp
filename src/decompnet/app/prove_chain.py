"""prove_chain: would the repair library reach the match from here? A bounded greedy chain of family children.

Hand sessions with the match-function skill answer that with `prove_chain.py`: at each step it asks the app's own
proposal code (`draft_repairs.variants`, the path drafts and the permuter's beam use) for every child of the current
source, keeps those of the chosen families, judges them with the exact judge and keeps the best child that beats the
current score, until 0, no improvement, or the step cap. Each step judges the first few children of every family
before it takes one (`survey`), and every child of the small families before it takes a weak one (`weak`); its first
round, one child of every family, whatever the cap has left. A whole-path audit matched 11 of 42 stalled functions with
the library alone that way; app helpers could only try one family at a time (try_local_repairs), each try a compile.

This is the same chain inside the app: judged by a small judge_pool (the app's judge, attach-only, recording
nothing), bounded in steps, in variants judged by the whole call (max_judged) and in seconds; `children` is only the
size of a batch. A call the cap stopped says how many children it left unjudged. Only a final source that beats the saved best goes
through the ordinary compile path (judged again, recorded, saved), so a chain that finds nothing records nothing and
spends no move-on count, and one that improves resets it like any better compile.

A source far from the match is first taken through the repairs that write one exact shape (structure_climb.py), before the
first step and after each; a step takes every improving child that still helps on top of its best one, and a child that adds
`volatile` to ordinary memory only when no other improves.

A step that found nothing better tries the repairs known to help only together before it stops (repair_companions.py).

`in_order` applies the named families in the order given instead, worse steps kept (repair_follow.py).

Project mode (a public decomp's own build, judged by objdiff per unit) has no standalone judge worker yet, so the
tool says so there (ROADMAP.md)."""
import re
import time
from collections import Counter

from ..network import NetworkError
from ..project import compiler_for
from . import agent_tokens, repair_companions, structure_climb

STEPS = 4
MAX_STEPS = 8
CHILDREN = 40
MAX_CHILDREN = 80
# A whole call's judged variants, as the skill script's --max-judged: without it only the clock ended a call, since
# `children` is a batch size and a batch with no improving child is followed by the next one.
MAX_JUDGED = 400
MAX_JUDGED_LIMIT = 2000
SECONDS = 120
WORKERS = 2
# Children of each family a step judges before it commits to the best one (`survey`).
FEW = 3
# A step whose best child gains less than this share of the score is `weak`: the families of at most SMALL children are
# judged whole before it is taken, once in a call and by at most LOOK children that the cap does not count, so the steps
# after it keep what they had.
WEAK = .15
SMALL = 24
LOOK = 400
# A call with at least this many climbs by the repairs of the C's shape before its first step, with fewer after it: a step that
# judges one child of every family finds the odd one that is nearly the whole match, and a small cap pays for few steps.
ROOMY = 1000
AGAIN = 600  # variants a capped call must have left to go on from its second source (`undone`): about two rounds of the families


def survey(options, left):
    """(options reordered, how many of them a step judges before it takes an improving child).

    A step used to take the best of its first improving batch, so a family whose children all came later was never
    judged (a near-miss at 1030 took small steps while another family reached 330 in one). Up to FEW children of every
    family now come first, one family after another, then the rest in the order given. In a capped run the survey takes
    at most half of the `left` variants, so later steps still have some, but never fewer than one per family, even past
    the cap (`first_round`). `options` is [(family, child)]; `left` is infinite (or sys.maxsize) without a cap."""
    seen, ranks = {}, []
    for family, _ in options:
        ranks.append(seen.get(family, 0))
        seen[family] = ranks[-1] + 1
    # stable: rounds, then the rest of the small families in rounds too, then the others in the given order
    order = sorted(range(len(options)), key=lambda i: ranks[i] if ranks[i] < FEW or seen[options[i][0]] <= SMALL
                   else SMALL)
    count = sum(rank < FEW for rank in ranks)
    if left != float('inf'):
        count = int(min(count, max(len(seen), left // 2)))
    return [options[i] for i in order], count


def first_round(options):
    """How many of a step's surveyed options are its first round, one child of every family: what the cap never cuts.

    Three matchers on one IDO -O1 game saw `--families all` stop at the cap without judging the family that closed the
    function, while naming it found the step at once: an earlier step had spent the cap judging its own later children
    (one stalled until child 388 of 400, so the next step's 130 families got none). The first round is now judged
    whatever the cap has left; the cap bounds everything after it, and no step starts once a first round went past it,
    so a call judges at most one round (a family count) more than the cap."""
    return len({family for family, _ in options})


def second_look(options, first):
    """How many of `survey`'s options are its first `first` and every child of the small families: what a step judges
    before it takes a weak improvement (`weak`), as far as its LOOK goes."""
    counts = Counter(family for family, _ in options)
    return max([first, *(i + 1 for i, (family, _) in enumerate(options) if counts[family] <= SMALL)])


def weak(result, best):
    """Whether a step's best child gains too little to be taken while small families are half judged. A near-miss at 360
    took a 330 from the survey and stopped there, while the 7th of the 16 children of store_run_order was 40, one
    repair from exact."""
    return result > best * (1 - WEAK)


def room(left, offset, first_round_size):
    """How many more children a step may judge: what the cap has left, or the rest of its first round if that is more."""
    return max(left, first_round_size - offset)


def settled_chain(source, generate, score, families=None, steps=STEPS, children=CHILDREN, check=lambda: None,
                  max_judged=None, settle=None, **more):
    """`_settled_chain`, then, when it is not exact, the target's listing written as C with its registers settled
    (register_settle.written_out): exact or nothing, and no reader's C, so it is asked last."""
    final, best, taken, notes = _settled_chain(source, generate, score, families, steps, children, check, max_judged, settle, **more)
    last = getattr(settle, 'written_out', None) if best and not families else None
    if last is None:
        return final, best, taken, notes
    try:
        family, child, exact, judged = last(source)
    except TimeoutError:
        return final, best, taken, [*notes, 'out of time before the listing written out as C']
    if child is None:
        return final, best, taken, notes
    return child, exact, [(family, exact, judged, judged)], [*notes, f'the repairs end at {best}; this is the listing written out as C: polish it']


def _settled_chain(source, generate, score, families=None, steps=STEPS, children=CHILDREN, check=lambda: None,
                   max_judged=None, settle=None, **more):
    """`chain`, with what no improving step leads to asked first: `settle(source)` -> register_settle.search's answer.

    An end at half the start's score or less is taken and the chain goes on from there, with what the search left of
    `max_judged` (half of it at least). A smaller gain waits: the chain runs from the source as it always did, its cap
    untouched, and the settled end is the answer only when it is the lower one (taken at once, 3495 -> 1990 cost a chain
    that reached 595 by itself)."""
    if settle is None or families:
        return chain(source, generate, score, families, steps, children, check, max_judged, **more)
    first = score([source])[0]
    if not first:
        return chain(source, generate, score, families, steps, children, check, max_judged, **more)
    notes = []
    try:
        family, child, best, judged = settle(source)
    except TimeoutError:
        return source, first, [], ["out of time while settling registers"]
    if child is None:
        return chain(source, generate, score, families, steps, children, check, max_judged, **more)
    step = (family, best, judged, judged)
    if best * 2 > first:
        final, reached, taken, notes = chain(source, generate, score, families, steps, children, check, max_judged, **more)
        if reached is not None and reached <= best:
            return final, reached, taken, notes
        return child, best, [step], [*notes, f"the steps by themselves end at {reached}"]
    if not best or steps < 2:
        return child, best, [step], notes
    left = max_judged and max(max_judged // 2, max_judged - judged)
    final, reached, taken, notes = chain(child, generate, score, families, steps - 1, children, check, left, **more)
    return final, reached, [step, *taken], notes


def chain(source, generate, score, families=None, steps=STEPS, children=CHILDREN, check=lambda: None,
          max_judged=None, look=LOOK, companions=True, shapes=True):
    """The greedy chain. `generate(source) -> [(family, child)]`, `score([sources]) -> [int | None]` (None: didn't
    compile). At most `max_judged` children are judged in all (not the start; None: the caller's `check` or `score`
    bounds it); at the cap an improving child already found is still taken. `look`: how many
    more one weak step may judge (`weak`; a near-miss of 720 lost two later steps when the cap paid for it).
    `companions`: whether to follow the repairs that only help together (repair_companions.py).
    `shapes`: whether to climb by the repairs of the C's shape around the steps (structure_climb.py), above a score of `NEAR`.
    Returns (final source, final score or None,
    [(family, score, scored, offered)], notes)."""
    left = float('inf') if max_judged is None else max_judged
    current = source
    best = score([source])[0]
    taken, notes = [], []
    if best is None:
        return current, None, taken, ["the revision doesn't compile with the judge"]
    followed = False
    undone = []  # a second source to go on from: its score is worse (structure_climb.Climb.undone)

    def second():
        """Two steps from the second source, with half of what the cap has left: whether they end below `best`."""
        nonlocal left, current, best
        start, value, path = undone.pop()
        spent = 0

        def counted(sources):
            nonlocal spent
            spent += len(sources)
            return score(sources)
        end, reached, more, _ = chain(start, generate, counted, families, 2, children, check,
                                      None if left == float('inf') else int(left // 2), 0, companions, False)
        left -= spent
        if reached is None or reached >= best:
            notes.append(f"from {value}, with m2c's spelling undone: {reached}, no better")
            return False
        current, best = end, reached
        taken[:] = [*path, *more]
        return True

    def together(options):
        """(repairs that only help together, their scores): repair_companions.closures, within the cap and the time."""
        nonlocal left
        if left <= 0 or not companions:
            return [], []
        try:
            ends = repair_companions.closures(current, options, generate, families)
            ends = ends[:int(min(left, len(ends)))]
            if ends:
                check()
            left -= len(ends)
            return ends, score([child for _, child in ends]) if ends else []
        except TimeoutError:
            notes.append(f"step {step}: out of time before the repairs that only help together")
            return [], []

    def climb(detours):
        """The shape repairs from here, by at most a share of what the cap has left. A small call's first climb that finds nothing
        is not counted against its cap (at most that share, once): it would cost the steps that did find something."""
        nonlocal left, current, best, spare
        if not shapes or best <= repair_companions.NEAR or left <= 0:
            return
        from .repair_follow import generator
        search = structure_climb.Climb(generator(generate, 'shapes').pairs, score, check, left * structure_climb.SHARE, families)
        if search.families:
            current, best, path = search.run(current, best, detours)
            taken.extend((family, value, search.judged, search.judged) for family, value in path)
            if detours and best and left - search.judged >= AGAIN:
                try:
                    if found := search.undone(current, best):
                        end, value, more = found
                        undone.append((end, value, [*taken, *((name, s, search.judged, search.judged) for name, s in more)]))
                except TimeoutError:
                    pass
            if path or not spare:
                left -= search.judged
            spare = False

    shaped = left >= ROOMY
    spare = not shaped
    if shaped:
        climb(True)
    for step in range(1, steps + 1):
        if best == 0:
            break
        if left < 0:  # an earlier step's first round went past the cap: once is all it may
            notes.append(f"step {step}: not started: the cap of {max_judged} judged variants (max_judged) is spent")
            break
        try:
            check()
        except TimeoutError:
            notes.append(f"stopped at step {step}: out of time")
            break
        options, seen = [], {current}
        for family, child in generate(current):
            if (not families or family in families) and child not in seen:
                seen.add(child)
                options.append((family, child))
        near = best <= repair_companions.NEAR and not followed
        if near:
            followed = True
            ends, end_scores = together(options)
            if any(s is not None and s < best for s in end_scores):
                best, index = min((s, i) for i, s in enumerate(end_scores) if s is not None)
                family, current = ends[index]
                taken.append((family, best, len(end_scores), len(ends)))
                continue
        options, first = survey(options, left)
        round_one = first_round(options)
        options, first = structure_climb.plain_first(current, options, first)
        round_one = min(round_one, first) if first else round_one
        look_end, looked = second_look(options, first), 0
        scores = []
        offset = 0
        out_of_time = moved = False
        try:
            # The cap is the size of a batch, not the end of the search: a batch with no improving child is not a stall
            # while children are left out (a 528-child step whose only improving child was number 131 stalled at 215 under
            # children=40, the 488 others never judged: the cap's order is one child per family, so a family's later
            # children come only after every family's earlier ones). Further batches are judged until one improves,
            # the children run out or the time does.
            while offset < len(options):
                found = min((s for s in scores if s is not None), default=best)
                looking = 0
                if offset >= first and found < best:
                    looking = min(look - looked, look_end - offset) if weak(found, best) else 0
                    if looking <= 0:
                        break
                if undone and offset >= first and found >= best and left >= AGAIN:
                    if moved := second():
                        break
                allowed = looking or room(left, offset, round_one)
                if allowed <= 0:
                    break
                check()
                batch = options[offset:offset + int(min(children, allowed))]
                if looking:
                    looked += len(batch)
                else:
                    left -= len(batch)
                scores += score([child for _, child in batch])
                offset += len(batch)
        except TimeoutError:
            out_of_time = True
            notes.append(f"stopped at step {step}: out of time (judged {offset} of {len(options)} children)")
            if not any(s is not None and s < best for s in scores):
                break
        if moved:
            continue
        improved = any(s is not None and s < best for s in scores)
        look = 0 if looked else look
        if offset < len(options) and left <= 0 and not out_of_time:
            notes.append(f"step {step}: stopped at the cap of {max_judged} judged variants (max_judged): "
                         f"{len(options) - offset} of {len(options)} children left unjudged")
            if not improved:
                break
        elif 0 < offset < len(options) and improved:
            notes.append(f"step {step}: {len(options) - offset} of {len(options)} children left out: one already "
                         f"improved after the first few of every family; name families to narrow it")
        elif offset >= max(first, children) + children:
            notes.append(f"step {step}: judged {offset} children in batches of {children}: none improved among the "
                         "first few of every family")
        options = options[:len(scores)]
        if not improved and not out_of_time:
            ends, end_scores = ([], []) if near else together(options)
            if not any(s is not None and s < best for s in end_scores):
                pairs = structure_climb.literal_pairs(current, options)[:int(max(0, min(left, structure_climb.PAIRS)))]
                try:
                    if pairs:
                        check()
                        end_scores = [*end_scores, *score([child for _, child in pairs])]
                        ends = [*ends, *pairs]
                        left -= len(pairs)
                except TimeoutError:
                    notes.append(f"step {step}: out of time before the pairs of a literal")
            options += ends
            scores += end_scores
        scored = [(s, i) for i, s in enumerate(scores) if s is not None]
        if not scored or min(scored)[0] >= best:
            before = best
            if step == 1 and not shaped:
                climb(True)
            if best < before or undone and left >= AGAIN and not out_of_time and second():
                continue
            notes.append(f"step {step}: no child of {len(options)} improves on {best} (judged {len(scored)})")
            break
        improving = [(s, *options[i]) for s, i in scored if s < best]
        plain = [row for row in improving if not structure_climb.added_volatile(current, row[2])]
        found, judged = min(improving, key=lambda row: row[0]), 0
        if plain and found[0]:  # (a match is a match)
            try:
                *found, judged = structure_climb.stack(current, plain, score, min(structure_climb.STACKED, max(0, left)))
            except TimeoutError:
                out_of_time = True
                found = min(plain, key=lambda row: row[0])
        best, family, current = found
        left -= judged
        taken.append((family, best, len(scored) + judged, len(options) + judged))
        if out_of_time:
            break
        climb(False)
    return current, best, taken, notes


def old_names(name, vram, asm='', meta=None):
    """The names a source saved before a rename may define the function by: `func_<VRAM>`, the name the target's listing
    still gives it (`glabel func_8012ED90_code_80126EA0`: an overlay's functions carry their segment), and the names the
    function's `meta` recorded (function_names.canonical_source)."""
    found = [f"func_{vram:08X}"] if isinstance(vram, int) else []
    found += re.findall(r'^[ \t]*glabel[ \t]+([A-Za-z_]\w*)', asm or '', re.M)
    naming = (meta or {}).get('naming') or {}
    found += [naming.get('original_name'), naming.get('previous_name')]
    return [old for old in dict.fromkeys(found) if old and old != name]


def current_name(source, name, vram, asm='', meta=None):
    """A source saved before a rename defines the function by an old name, and the families look it up by its name: they
    propose nothing (13 of 34 stalls in the whole-path audit; 9 of 20 near-misses of one IDO game, whose overlay functions
    were saved as `func_<VRAM>_code_<SEGMENT>`, offered no child at all)."""
    from ..forks.csource import find
    from .function_names import rename_identifiers
    if find(source, name) is not None:
        return source
    for old in old_names(name, vram, asm, meta):
        if find(source, old) is not None:
            return rename_identifiers(source, {old: name})
    return source


def generator(net, proj, fn, flags):
    from . import (
        draft_repairs,
        fence_plans,
        float_literal_words,
        library_registry,
        local_array_initializers,
        register_partition,
        repair_asm,
        rodata_literal,
        spill_slots,
        switch_tables,
        symbol_neighbours,
    )
    ctx = net._context(proj['id'], fn['unit'])
    words = float_literal_words.read(net, proj, fn)
    arrays = local_array_initializers.read(net, proj, fn)
    literals = rodata_literal.read(net, proj, fn)
    header = ctx['header'] if ctx else ''
    tables = switch_tables.read(net, proj, fn)
    scope = draft_repairs.promoted_entry_repairs.scope(net, proj, fn)

    def generate(source):
        source = current_name(source, fn['name'], fn['vram'], fn['asm'] or '', _meta(fn))
        asm = repair_asm.current(net, proj, fn, source)
        callees = draft_repairs.capture_followup_repairs.callee_evidence(net, proj, fn, source)

        def library(name, entry_scope):
            labels = draft_repairs.Labels()
            texts = draft_repairs.variants(source, name, proj['arch'], asm, flags, labels, limit=None, header=header,
                                           tables=tables, callees=callees, entry_scope=entry_scope, words=words)
            return draft_repairs.pairs(texts, labels)
        # every family of a source: `families` may name any of them
        found = [*symbol_neighbours.proposals(net, proj, fn, source, asm, header), *spill_slots.measured(net, proj, fn, source),
                 *rodata_literal.variants(source, fn['name'], literals),
                 *register_partition.measured(net, proj, fn, source),
                 *local_array_initializers.variants(source, fn['name'], arrays, bool(dict(proj).get('big_endian', True))),
                 *fence_plans.measured(net, proj, fn, source),
                 *library(fn['name'], scope)]
        # A family edits the function it is given, so the static helpers the target inlines are asked for too, as the Deep
        # Permuter does: with four vectors set in a helper, the function's own children stopped at 1465, the helper's reach 0.
        for helper in library_registry.helpers(source, fn['name']):
            known = set(found)
            found += [pair for pair in library(helper, None) if pair not in known]
        return found
    return generate


def _meta(fn):
    import json
    try:
        meta = dict(fn).get('meta')
        return json.loads(meta) if isinstance(meta, str) else meta or {}
    except ValueError:
        return {}


def _families(families):
    if families in (None, '', 'all') or families == ['all']:
        return None
    if isinstance(families, str):
        families = [f for f in families.replace(',', ' ').split()]
    return {str(f).strip() for f in families if str(f).strip()} or None


def run(net, agent, slug, function, revision, families=None, steps=STEPS, children=CHILDREN, max_judged=MAX_JUDGED,
        in_order=False):
    from . import repair_follow
    search = repair_follow.chain(families, function) if in_order else settled_chain
    fn = net._function(function, slug)
    if net.fork_slug(slug):
        raise NetworkError('prove_chain works in ROM projects only for now: this project is judged by its own build. '
                           'Use try_local_repairs with one family at a time instead.')
    source, actual = agent_tokens.candidate(net, agent, slug, function)
    if actual != revision:
        raise agent_tokens.stale(net, agent, fn, revision, source, actual)
    steps = max(1, min(MAX_STEPS, int(steps or STEPS)))
    children = max(1, min(MAX_CHILDREN, int(children or CHILDREN)))
    max_judged = max(1, min(MAX_JUDGED_LIMIT, int(max_judged or MAX_JUDGED)))
    proj = net._project(slug)
    own = compiler_for(net.cfg(proj), fn['vram'], fn)
    flags = own['flags'].split() if isinstance(own.get('flags'), str) else own.get('flags') or []
    from . import judge_pool, native_agent_judge, refused_calls, register_settle
    deadline = time.monotonic() + SECONDS

    def check():
        if time.monotonic() > deadline:
            raise TimeoutError

    generate = generator(net, proj, fn, flags)

    def extra(judge):
        return {} if in_order else {'settle': register_settle.settler(net, proj, fn, generate, judge, check)}

    def climb(score, rows):
        # first, the exact C the library's call-argument guard would withhold: no step of the chain can reach it
        if not _families(families) and (found := refused_calls.exact(net, proj, fn, source, score)):
            return found
        return search(source, generate, score, _families(families), steps, children, check, max_judged, **extra(rows))

    with native_agent_judge.session(net, proj, fn) as native:
        if native is not None:
            with native_agent_judge.BatchScorer(
                native, slug, fn, own['toolchain'], flags, check, deadline, pool_workers=WORKERS
            ) as scorer:
                final, best, taken, notes = climb(scorer.score_many, scorer.rows_many)
                if best is None:
                    scorer.ensure_error(source)
                errors = scorer.errors
        else:
            with judge_pool.JudgePool(slug, fn, own['toolchain'], flags, size=WORKERS, net=net) as pool:
                final, best, taken, notes = climb(lambda sources: pool.judge_many(sources, check=check, chunk=WORKERS * 4),
                                                  lambda sources: pool.judge_rows_many(sources, check, WORKERS * 4))
                errors = list(pool.errors)
    from . import repair_rules
    return report(net, agent, slug, function, final, best, taken, notes + repair_rules.skipped_notes(), errors,
                  heading=repair_follow.HEADING if in_order else HEADING)


HEADING = 'Greedy chain of library families, judged with the exact judge (nothing recorded yet):'


def report(net, agent, slug, function, final, best, taken, notes, errors, heading=HEADING):
    lines = [heading]
    for number, (family, score, scored, offered) in enumerate(taken, 1):
        lines.append(f'  step {number}  {family}  -> {score}  ({scored} of {offered} children judged)')
    lines += [f'  {note}' for note in notes]
    if best is None:
        return '\n'.join(lines + [f'  First error: {errors[0][:300]}' if errors else ''])
    start = net._function(function, slug)['best_score']
    if not taken or (start is not None and best >= start):
        lines.append(f'Final {best} does not beat the saved best {start}: nothing saved, no move-on count spent. '
                     'Name other families (search_learnings lists the ones its entries used), or edit by hand.')
        return '\n'.join(lines)
    from .tools import _compile
    lines.append(f'Final {best}; judged again and recorded through compile_and_diff:')
    lines.append(_compile(net, agent, slug, function, final))
    return '\n'.join(lines)
