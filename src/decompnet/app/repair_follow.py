"""Repairs applied in the order an agent names them, kept when a step scores worse.

`prove_chain` takes a step only when it improves, so a match whose repairs pay off together is out of its reach: a guard
turned round for a cursor rewrite that only then exists, a bound read again from its global before the cursors can be
folded. A 67-instruction N64 loop (KMC GCC 2.7.2) went 570 -> 970 -> 940 -> 940 -> 60 -> 0 by five library families,
and the greedy chain from the same C stopped at 480 after 400 judged children. Matching sessions and the learnings name
such families in order; this follows them.

A small beam: for each named family in turn, `CHILDREN` of that family's children (`chosen`) of each of the `WIDTH`
best sources of the step before are judged, and the `WIDTH` best children go on, better or worse. A family with no
child here is passed over with the sources unchanged; one that is needed twice is named twice. The best source seen anywhere is the
answer, never the last one because it is last, and it is saved only when it beats the saved best (prove_chain.report).
A source the family has no child for keeps its place beside the others' children.

Bound: at most `WIDTH * CHILDREN` compiles a family named (`WIDTH * LAST` for the last), `MAX_FAMILIES`
families, and the call's own `max_judged` and seconds. It runs only when an agent asks. Three such orders tried
blindly on 96 open functions of N64 games reached a lower score than the greedy chain over the same families on one of them, and a higher one on 27, so nothing runs orders by itself
(docs/learnings/experiment/repair-orders-followed-blindly-against-the-greedy-chain.md)."""
from collections import Counter

WIDTH = 3
CHILDREN = 6
LAST = 32  # of the last family named: nothing is built on its children, so they don't multiply
MAX_FAMILIES = 24
HEADING = ('Library families applied in the order given, worse steps kept, judged with the exact judge (nothing recorded '
           'yet):')


def chosen(parent, children):
    """The `CHILDREN` of a family's children to judge: its first ones, and always the one that rewrites the most lines.
    A family that does one site at a time offers all of them together too, but after the single ones: a 14-family order
    of an N64 C++ function (IDO 5.3) stayed at 10957 on six of eighteen float literals, while the ninth child, every
    literal at once, scored 150 and the rest of the order took it to 0."""
    if len(children) <= CHILDREN:
        return children
    before = Counter(parent.splitlines())

    def rewritten(child):
        return sum((Counter(child.splitlines()) - before).values())
    first = children[:CHILDREN]
    most = max(children, key=rewritten)  # (the first of equals)
    return first if most in first else [*first[:-1], most]


def follow(source, generate, score, order, check=lambda: None, max_judged=None):
    """`generate(source, family) -> [child]`, `score([sources]) -> [int | None]` (None: didn't compile). Returns what
    prove_chain.chain does: (best source, its score or None, [(family, score, scored, offered)], notes), the steps being
    the families that led to the best source."""
    best = score([source])[0]
    if best is None:
        return source, None, [], ["the revision doesn't compile with the judge"]
    left = float('inf') if max_judged is None else max_judged
    final, taken, notes = source, [], []
    beam, seen = [(best, source, [])], {source}
    for number, family in enumerate(order, 1):
        children, kept, offered, unjudged = [], [], 0, 0
        try:
            for value, parent, path in beam:
                check()
                made = dict.fromkeys(generate(parent, family))
                if not made:  # nothing of this family to do there: that source goes on as it is
                    kept.append((value, parent, path))
                fresh = [child for child in made if child not in seen]
                offered += len(fresh)
                fresh = fresh[:LAST] if number == len(order) else chosen(parent, fresh)
                batch = fresh[:int(min(len(fresh), left))]
                unjudged += len(fresh) - len(batch)
                left -= len(batch)
                seen.update(batch)
                if batch:
                    children += [(value, child, path) for child, value in zip(batch, score(batch)) if value is not None]
        except TimeoutError:
            notes.append(f'stopped at step {number} ({family}): out of time')
            break
        if children:
            children.sort(key=lambda item: item[0])  # stable: the family's own order among equals
            stepped = [(value, child, path + [(family, value, len(children), offered)])
                       for value, child, path in children[:WIDTH]]
            notes.append(f'{family}: {stepped[0][0]}')
            # the best step always goes on, however much better a source that was passed over is
            beam = stepped[:1] + sorted(stepped[1:] + kept, key=lambda item: item[0])[:WIDTH - 1]
            if stepped[0][0] < best:
                best, final, taken = stepped[0]
        elif not unjudged:
            notes.append(f"{family}: {'no child compiled' if offered else 'no child here'}, passed over")
        if unjudged:
            notes.append(f'stopped at the cap of {max_judged} judged variants (max_judged): {unjudged} children of '
                         f'{family} and {len(order) - number} later families left')
            break
        if best == 0:
            break
    return final, best, taken, notes


def names(families):
    """The families in the order given, a repeated name kept (a family may be needed twice)."""
    from ..network import NetworkError
    if isinstance(families, str):
        families = families.replace(',', ' ').split()
    order = [str(family).strip() for family in families or () if str(family).strip()]
    if not order or order == ['all']:
        raise NetworkError('in_order follows named families: give `families` in the order to apply them.')
    if len(order) > MAX_FAMILIES:
        raise NetworkError(f'in_order follows at most {MAX_FAMILIES} families a call; {len(order)} were named. Follow '
                           'the first ones, then go on from what they reach.')
    return order


def generator(generate, name):
    """`generate(source) -> [(family, child)]` (prove_chain.generator) asked for the named families only, so the others'
    children are not made only to be thrown away: all of them take minutes on some functions. `of(source, family)` gives
    that family's children; `of.pairs(source, families)` asks for several in one request, which reads the listing, the
    callees and the diffs once instead of once a family."""
    import types

    from . import repair_generation
    holder = types.SimpleNamespace()  # one cache for the call: the beam's sources come back for every family

    def pairs(source, families):
        families = set(families)
        if not families:
            return []
        with repair_generation.session(holder, ('prove_chain in order', name, *sorted(families)), None, families):
            return [(found, child) for found, child in generate(source) if found in families]

    def of(source, family):
        return [child for _, child in pairs(source, {family})]
    of.pairs = pairs
    return of


def chain(families, name):
    """prove_chain.chain's signature over `follow`: what `prove_chain.run` calls when the order is to be kept."""
    order = names(families)

    def run(source, generate, score, _families, _steps, _children, check, max_judged):
        return follow(source, generator(generate, name), score, order, check, max_judged)
    return run
