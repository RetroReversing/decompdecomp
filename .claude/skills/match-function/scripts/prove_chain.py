#!/usr/bin/env python3
"""Does a chain of library repairs reach the match from here? Apply the best child of chosen families, step by step.

After a manual match, step 5 of the skill asks whether the permuter could have found the steps. This answers it for the
families you name, without the Deep Permuter: at each step it asks the app's own proposal code
(`draft_repairs.variants`, the path drafts and the permuter's beam use) for every child of the current source, keeps
those from the chosen families, scores them one by one with the standalone judge (fast_judge.py) and keeps the best
child that beats the current score. It stops at 0, when no child improves, after --steps, or at --max-judged. Bounded:
--max-judged caps the variants judged in the whole run (default 400, about 40 seconds of judging; every child, merge
and lookahead child counts), one judge worker, nothing parallel. --children (default 80) is only the size of a batch: a
batch with no improving child is followed by the next one. Before a step takes an improving child it judges the first
few children of every family (decompnet.app.prove_chain.survey: at most half of what the cap leaves, one per family at
least), so a much larger step from a late family is not missed. That first round, one child of every family, is judged
even when the cap has less left (so a run can judge one round past --max-judged), and no step starts after a first
round went past it. A run stopped by the cap says so and how many it left unjudged; raise it with --max-judged N, or
remove it with --max-judged 0. The families are the app's: the pinned library's JSON rules and the home's own
(add_repair_rule, `<home>/.decomp/repair-rules`) included, with the target's assembly for their `asm_matches` guards.

A source above 200 is taken through the repairs that write one exact shape, several in a step and a few ways
through a worse score (decompnet.app.structure_climb), first with 1000 variants or more to judge, else after the first
step, and again after each step; a step takes every improving child
that still helps on top of its best one, and one that adds `volatile` to ordinary memory only when no other improves.

With --combine K (default 0: off), a step where no single child improves tries combinations before stopping: children
of that step merged two at a time, then three at a time, each merge only when the children's edits touch different
parts of the source (`merge`). Several learnings needed edits that are each worse alone and exact together
(walked-table-index: three; call-carrier-pointer-split, collapsed-guard-lifetime-merge: two). Children are ranked by
the rows of the target's difference they fix (the judge's rows against the parent's: `row_coverage`), not by total
score alone: a child that fixes at least one differing row is kept though its total is worse, and combinations of
children that each fix rows of their own come first, fewest predicted differing rows first. The K best by score are
combined as before after those. At most --combine-limit merges are judged, only on a stalled step. `--no-rows` ranks
by score alone (the older search; docs/learnings/finding/row-coverage-combinations.md has the comparison).

    prove_chain.py --slug SLUG --function FUNC [SOURCE.c] [--families a,b,c | all] [--steps 8] [--children 80]
                   [--max-judged 400] [--combine 10] [--out BEST.c] [--list] [--flags '...' | --fp-flip]
                   [--near FINISHED.c]

`--in-order` applies the named families in the order given instead, worse steps kept (families that build on each other).

`--flags` / `--fp-flip` judge and propose under another profile (the function's flags with the other `-mfp32`/`-mfp64`):
the families' children are built and scored under it, as the Deep Permuter's profile climb does.

`--near FINISHED.c` judges only the children that change a line SOURCE.c doesn't share with FINISHED.c. It is for asking
whether any family makes one edit of a finished match (SOURCE.c: the match with that edit undone): on a function of
1,000 instructions and more every family together offers thousands of children a step, a capped run judges a tenth of
them, and "nothing improves" then says nothing about the edit.

SOURCE.c defaults to the app's saved best (read through the app, no claim). `--list` prints which families produce
children for the source and how many, then exits (a family that produces none cannot be in the chain). Each step prints
`step N  family  score  (children scored)`; the chain ends with the final score, and --out keeps the final source.
It scores with the app's judge, so a chain that reaches 0 is a candidate for compile_and_diff, not yet a recorded match.
Run it with the python of a setup.py session (it imports decompnet): `$UV_PROJECT_ENVIRONMENT/bin/python prove_chain.py`.
"""
import argparse
import difflib
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimlost  # noqa: E402
import fast_judge  # noqa: E402

from decompnet.app import row_coverage, structure_climb  # noqa: E402
from decompnet.app.prove_chain import current_name as _current_name  # noqa: E402
from decompnet.app.prove_chain import LOOK, ROOMY, first_round, room, second_look, survey, weak  # noqa: E402
from decompnet.app.repair_companions import NEAR, closures  # noqa: E402
from decomprepair import compose  # noqa: E402

DEFAULT_STEPS = 8
DEFAULT_CHILDREN = 80
# A whole run's judged variants: --children is only a batch size, and runs meant to judge a few hundred judged 850-1800.
DEFAULT_MAX_JUDGED = 400
DEFAULT_COMBINE = 0  # off: on three three-edit learnings neither the score nor the row ranking found one (docs/learnings/finding/draft-start-candidates.md, docs/learnings/experiment/row-coverage-combinations.md)
DEFAULT_COMBINE_LIMIT = 200
DEFAULT_LOOKAHEAD = 3  # stalled step: children of the 3 most promising non-improving children are judged too
DEFAULT_LOOKAHEAD_CHILDREN = 40


def merge(base, children):
    """One source with every child's edits of `base`, or None when two of them touch the same tokens (decomprepair
    compose.merge: the library's searches and this one share it)."""
    return compose.merge(base, children)


def row_combinations(base, scored, cover, parent_bad, k=DEFAULT_COMBINE, limit=DEFAULT_COMBINE_LIMIT):
    """[(families joined by +, merged source)] of the children that fix rows of the parent's difference (`cover`:
    {child: (fixed, broken)}, row_coverage.coverage), in pairs and triples that each fix rows of their own,
    those predicted to leave the fewest rows first; at most `limit`. Children from one family are not combined
    (their edits are alternatives)."""
    items = [(score, family, child, cover[child]) for score, family, child in scored if child in cover]
    kept = row_coverage.rank_children(items, max(k, 1) * 3, per_family=3)
    out, seen = [], {base}
    for _, group in row_coverage.groups(parent_bad, [item[3] for item in kept], limit=limit * 6):
        members = [kept[i] for i in group]
        if len({m[1] for m in members}) < len(members):
            continue
        merged = members[0][2]
        for member in members[1:]:
            merged = merge(base, [merged, member[2]]) if merged is not None else None
        if merged is not None and merged not in seen:
            seen.add(merged)
            out.append(("+".join(m[1] for m in members), merged))
            if len(out) >= limit:
                break
    return out


def combinations(base, scored, k=DEFAULT_COMBINE, limit=DEFAULT_COMBINE_LIMIT):
    """[(families joined by +, merged source)] of the k best scored children (`scored`: [(score, family, child)]),
    pairs first, then triples whose three pairs all merged; at most `limit`."""
    top = sorted(scored, key=lambda row: row[0])[:k]
    out, pairs, seen = [], set(), set()
    for size in (2, 3):
        for group in itertools.combinations(range(len(top)), size):
            if len(out) >= limit:
                return out
            if size == 3 and not all(p in pairs for p in itertools.combinations(group, 2)):
                continue
            merged = merge(base, [top[i][2] for i in group])
            if merged is None or merged in seen or merged == base:
                continue
            if size == 2:
                pairs.add(group)
            seen.add(merged)
            out.append(("+".join(top[i][1] for i in group), merged))
    return out


class Budget:
    """The variants a run may still judge: `cap` in all, or any number when it is 0 or None."""

    def __init__(self, cap):
        self.cap, self.judged = cap or 0, 0

    def left(self):
        return max(self.cap - self.judged, 0) if self.cap else sys.maxsize

    def overrun(self):
        """A step's first round went past the cap: no further step starts (prove_chain.first_round)."""
        return bool(self.cap) and self.judged > self.cap

    def stopped(self, step, unjudged, log):
        log(f"step {step}  stopped at the cap of {self.cap} judged variants: {unjudged} left unjudged "
            "(raise with --max-judged N, 0: no cap)")


def _bad_count(rows):
    """The number of the judge's differing rows (Judge.rows), or None without rows."""
    return len(row_coverage.bad(rows)) if rows else None


def prove(source, generate, score, families, steps=DEFAULT_STEPS, children=DEFAULT_CHILDREN, log=print,
          combine=DEFAULT_COMBINE, combine_limit=DEFAULT_COMBINE_LIMIT, rows=None, lookahead=DEFAULT_LOOKAHEAD,
          lookahead_children=DEFAULT_LOOKAHEAD_CHILDREN, rank_signal=None, max_judged=DEFAULT_MAX_JUDGED):
    """The greedy chain. `generate(source) -> [(family, child)]`, `score(source) -> int | None` (None: didn't
    compile, never an improvement). A stalled step (no single child improves) searches combined steps when
    `combine` > 0:
      - the `combine` children that did not improve, ranked by how few of the judge's rows still differ
        (`rows(source) -> (score, rows)`, Judge.rows; by score without rows), merged in pairs and triples of
        different families (decomprepair compose.compositions), with the older row-coverage and score merges;
      - then, with `lookahead` > 0, the children of the best `lookahead` of them (two steps whose first is no
        better alone), at most `lookahead_children` each.
    A combined step is taken when it beats the score, or ties it with fewer differing rows (a plateau move, never
    to a source seen before). `rank_signal(parent, child) -> (penalty, note)` (register_explain.dead_end: a child that
    turns a block-local value global) demotes a child in that ranking; it never stops an improving child.
    At most `max_judged` variants are judged in all (children, merges and lookahead children; not the start; 0 or None:
    no cap). At the cap, an improving child already found is still taken; the log says what was left unjudged.
    Returns (final source, final score, [(family, score)])."""
    current, best = source, score(source)
    if best is None:
        raise SystemExit("the starting source doesn't compile with the judge: fix that first (is its name the function's?)")
    best_bad = _bad_count(rows(current)[1]) if rows and combine else None
    chain, visited = [], {current}
    budget, look = Budget(max_judged), LOOK  # (one weak step's second look, which the cap does not count)
    log(f"start  score {best}" + (f", {best_bad} differing rows" if best_bad is not None else ""))
    followed = False

    def climb(detours):
        """The repairs of the C's shape from here (structure_climb), by a share of what the budget has left."""
        nonlocal current, best, best_bad
        if best <= NEAR or budget.left() <= 0:
            return
        from decompnet.app.repair_follow import generator as named
        search = structure_climb.Climb(named(generate, "shapes").pairs, lambda sources: [score(one) for one in sources],
                                       left=budget.left() * structure_climb.SHARE, allowed=families)
        if not search.families:
            return
        current, best, path = search.run(current, best, detours)
        budget.judged += search.judged
        for family, value in path:
            chain.append((family, value))
            log(f"shape   {family}  {value}")
        if path:
            visited.add(current)
            log(f"shape   ends at {best}  ({search.judged} judged)")
            best_bad = _bad_count(rows(current)[1]) if rows and combine else None

    if (shaped := budget.left() >= ROOMY):  # (a small budget: after the first step, as the app's chain does)
        climb(True)
    for step in range(1, steps + 1):
        if best == 0:
            break
        if budget.overrun():
            log(f"step {step}  not started: the cap of {budget.cap} judged variants is spent "
                "(raise with --max-judged N, 0: no cap)")
            break
        options, seen = [], {current}
        for family, child in generate(current):
            if (families is None or family in families) and child not in seen:
                seen.add(child)
                options.append((family, child))
        near = best <= NEAR and not followed
        if near:  # once, before the step's own children: a dozen compiles
            followed = True
            if taken := _together(current, best, options, generate, families, score, budget):
                best, family, current, best_bad = taken
                visited.add(current)
                chain.append((family, best))
                log(f"step {step}  {family}  {best}  (repairs that help together)")
                continue
        scored, cover, bad = [], {}, {}
        parent_rows = rows(current)[1] if rows and combine else None
        parent_bad = row_coverage.bad(parent_rows) if parent_rows else None
        options, first = survey(options, budget.left())
        look_end, looked = second_look(options, first), 0  # a weak improvement waits for the rest of the small families
        round_one = first_round(options)  # one child of every family: judged whatever the cap has left
        options, first = structure_climb.plain_first(current, options, first)
        round_one = min(round_one, first) if first else round_one
        offset = 0
        # --children is the size of a batch: a batch with no improving child is not a stall while children are left
        # out (func_8005502C: 528 children, the improving one number 131, stalled at 215 under --children 40 because the
        # cap's order is one child per family, so a family's later children come after every family's earlier ones).
        while offset < len(options):
            closest = min((row[0] for row in scored), default=best)
            looking = 0
            if offset >= first and closest < best:
                looking = min(look - looked, look_end - offset) if weak(closest, best) else 0
                if looking <= 0:
                    break
            allowed = looking or room(budget.left(), offset, round_one)
            if allowed <= 0:
                break
            batch = options[offset:offset + min(children, allowed)]
            if looking:
                looked += len(batch)
            else:
                budget.judged += len(batch)
            for family, child in batch:
                if rows and combine:
                    result, child_rows = rows(child)
                    if result is not None and child_rows:
                        bad[child] = _bad_count(child_rows)
                        if parent_bad:
                            cover[child] = row_coverage.coverage(parent_bad, child_rows)
                else:
                    result = score(child)
                if result is not None:
                    scored.append((result, family, child))
            offset += len(batch)
            found = bool(scored) and min(row[0] for row in scored) < best
            if not found and offset >= first and offset < len(options) and budget.left():
                log(f"step {step}  note: no child of the first {offset} improves on {best}; judging the other "
                    f"{len(options) - offset} of {len(options)}")
        improved = bool(scored) and min(row[0] for row in scored) < best
        look = 0 if looked else look
        if offset < len(options):
            if not improved:  # only the cap ends a step's batches without an improving child
                budget.stopped(step, f"{len(options) - offset} of {len(options)} children", log)
                break
            if budget.left():
                log(f"step {step}  note: {len(options) - offset} of {len(options)} children left out: one already "
                    "improved after the first few of every family (name --families to narrow it)")
            else:
                log(f"step {step}  note: the cap of {budget.cap} judged variants was reached: "
                    f"{len(options) - offset} of {len(options)} children left unjudged")
        taken = None
        if not improved and not near:
            taken = _together(current, best, options, generate, families, score, budget)
        if not improved and not taken and (pairs := structure_climb.literal_pairs(current, options)[:budget.left()]):
            budget.judged += len(pairs)
            ends = [(result, family, child, None) for family, child in pairs if (result := score(child)) is not None]
            taken = min((end for end in ends if end[0] < best), key=lambda end: end[0], default=None)
        if not improved and not taken and combine and scored:
            taken = _combined_step(step, current, best, best_bad, scored, cover, bad, parent_bad, generate, families,
                                   score, rows, combine, combine_limit, lookahead, lookahead_children, rank_signal,
                                   visited, log, budget)
        if taken:
            result, family, child, child_bad = taken
            current, best, best_bad = child, result, child_bad
            visited.add(child)
            chain.append((family, result))
            log(f"step {step}  {family}  {result}  (combined step)")
            continue
        if not improved and step == 1 and not shaped:
            before = best
            climb(True)
            if best < before:
                continue
        if not improved:
            log(f"step {step}  no child of {len(options)} improves on {best} (scored {len(scored)}): stopped")
            break
        result, family, child = min(scored, key=lambda row: row[0])
        plain = [row for row in scored if row[0] < best and not structure_climb.added_volatile(current, row[2])]
        if plain and result:
            result, family, child, judged = structure_climb.stack(current, plain, lambda sources: [score(one) for one in sources],
                                                                  min(structure_climb.STACKED, budget.left()))
            budget.judged += judged
            if rows and combine and child not in bad:
                bad[child] = _bad_count(rows(child)[1])
        current, best, best_bad = child, result, bad.get(child, best_bad)
        visited.add(child)
        chain.append((family, result))
        log(f"step {step}  {family}  {result}  ({len(scored)} of {len(options)} children scored)")
        climb(False)
    log("matched: score 0" if best == 0 else f"final score {best}")
    return current, best, chain


def settled_prove(source, generate, score, families, steps=DEFAULT_STEPS, settle=None, log=print, **more):
    """`_settled_prove`, then, when it is not exact, the target's listing written as C with its registers settled
    (register_settle.written_out): exact or nothing, and no reader's C, so it is asked last."""
    found = _settled_prove(source, generate, score, families, steps, settle, log, **more)
    last = getattr(settle, 'written_out', None) if families is None and found[1] else None
    if last is None:
        return found
    family, child, best, judged = last(source)
    log(f"the listing written out as C: {'not exact' if child is None else 'score 0, polish it'} ({judged} judged)")
    return found if child is None else (child, best, [(family, best)])


def _settled_prove(source, generate, score, families, steps=DEFAULT_STEPS, settle=None, log=print, max_judged=DEFAULT_MAX_JUDGED,
                  **more):
    """`prove`, with what no improving step leads to asked first: `settle(source)` -> register_settle.search's answer. The
    same rule as the app's `prove_chain.settled_chain`: an end at half the score or less is where the chain goes on from,
    a smaller gain is the answer only when the chain by itself ends higher."""
    first = score(source) if settle and families is None else None
    family, child, best, judged = settle(source) if first else (None, None, None, 0)
    if first:
        log(f"spellings with their registers settled: {'nothing better' if child is None else best} ({judged} judged)")
    if child is None or best * 2 > first:
        found = prove(source, generate, score, families, steps, log=log, max_judged=max_judged, **more)
        return found if child is None or found[1] <= best else (child, best, [(family, best)])
    if not best or steps < 2:
        log("matched: score 0" if not best else f"final score {best}")
        return child, best, [(family, best)]
    left = max_judged and max(max_judged // 2, max_judged - judged)
    final, reached, chain = prove(child, generate, score, families, steps - 1, log=log, max_judged=left, **more)
    return final, reached, [(family, best), *chain]


def _together(current, best, options, generate, families, score, budget):
    """(score, families, source, None) of the best repairs that only help together (repair_companions), or None."""
    ends = closures(current, options, generate, families)[:budget.left()]
    budget.judged += len(ends)
    scored = [(result, family, child) for family, child in ends if (result := score(child)) is not None]
    found = min(scored, key=lambda row: row[0], default=None)
    return (*found, None) if found and found[0] < best else None


def _judge(source, score, rows):
    """(score, differing rows or None)."""
    if rows:
        result, found = rows(source)
        return result, _bad_count(found)
    return score(source), None


def _better(result, count, best, best_bad):
    return result is not None and (result < best or (result == best and count is not None and best_bad is not None
                                                      and count < best_bad))


def _combined_step(step, current, best, best_bad, scored, cover, bad, parent_bad, generate, families, score, rows,
                   combine, combine_limit, lookahead, lookahead_children, rank_signal, visited, log, budget):
    """A stalled step's search over combined steps (prove's docstring): (score, families, source, rows) or None."""
    notes = {}
    items = sorted(((bad.get(child, 10**6), result, family, child) for result, family, child in scored),
                   key=lambda item: (item[0], item[1]))
    if rank_signal:  # asked only of the few children that could be ranked in: it costs a compile each
        for index, (count, result, family, child) in enumerate(items[:max(combine, 1) * 3]):
            penalty, note = rank_signal(current, child)
            if penalty:
                notes[family] = note
                items[index] = (count + penalty * 10**3, result, family, child)
    ranked = compose.rank(items, combine)
    for family, note in list(notes.items())[:3]:
        log(f"step {step}  note: {family} demoted ({note})")
    merged = [(f, c) for f, c in compose.compositions(current, ranked, limit=combine_limit)]
    have = {c for _, c in merged}
    if cover:
        merged += [m for m in row_combinations(current, scored, cover, parent_bad, combine, combine_limit) if m[1] not in have]
        have = {c for _, c in merged}
    merged += [m for m in combinations(current, scored, combine, combine_limit) if m[1] not in have]
    merged = merged[:combine_limit]
    found = []
    fresh = [(family, child) for family, child in merged if child not in visited]
    batch = fresh[:budget.left()]
    budget.judged += len(batch)
    for family, child in batch:
        result, count = _judge(child, score, rows)
        if _better(result, count, best, best_bad):
            found.append((result, count if count is not None else 0, family, child))
    judged_merges = len(merged) if len(batch) == len(fresh) else len(batch)
    log(f"step {step}  no single child improves; {judged_merges} merges of the best {len(ranked)} judged"
        + (f", {len(found)} better" if found else ""))
    unjudged = len(fresh) - len(batch)
    if unjudged and not found:
        budget.stopped(step, f"{unjudged} of {len(fresh)} merges" + (" and the lookahead" if lookahead else ""), log)
    if not found and not unjudged and lookahead:
        parents = ranked[:lookahead]
        for index, (_, _, family, child) in enumerate(parents):
            if not budget.left():  # not expanded: proposing a parent's children costs the judge too
                budget.stopped(step, f"the lookahead of {len(parents) - index} of {len(parents)} children", log)
                break
            eligible, offered = [], set()
            for second, grandchild in generate(child):  # one per source, however many families proposed it
                if ((families is None or second in families) and grandchild not in visited and grandchild != current
                        and grandchild not in offered):
                    offered.add(grandchild)
                    eligible.append((second, grandchild))
            eligible = eligible[:lookahead_children]
            batch = eligible[:budget.left()]
            budget.judged += len(batch)
            for second, grandchild in batch:
                result, count = _judge(grandchild, score, rows)
                if _better(result, count, best, best_bad):
                    found.append((result, count if count is not None else 0, f"{family}>{second}", grandchild))
            if len(batch) < len(eligible):
                rest = len(parents) - index - 1
                budget.stopped(step, f"{len(eligible) - len(batch)} of {len(eligible)} lookahead children"
                               + (f" and the lookahead of {rest} more" if rest else ""), log)
                break
        else:
            log(f"step {step}  lookahead: children of the best {len(parents)} non-improving judged"
                + (f", {len(found)} better" if found else ", none better"))
    if not found:
        return None
    result, count, family, child = min(found, key=lambda row: (row[0], row[1]))
    return result, family, child, (count if rows else None)


def tolerant(judge_call, refused, log=print):
    """`judge_call` (Judge.score or Judge.rows) that answers `refused` for a source the judge refuses with an error,
    instead of ending the run. A child can name something the judge cannot check (a family turned a raw overlay-slot
    read into `D_800019C8`, an address several ROM overlays cover: "Cannot verify bytes"); the worker answers such a
    source with an error, which fast_judge raises as SystemExit, and one child of ~300 ended an 1,064-instruction
    function's whole chain at its first batch. Each distinct error is said once."""
    said = set()

    def call(source):
        try:
            return judge_call(source)
        except SystemExit as error:
            message = str(error)
            if message not in said:
                said.add(message)
                log(f"note: the judge refused a source ({message}); it gets no score and the chain goes on")
            return refused
    return call


def dead_end_signal(judge):
    """prove's `rank_signal`: register_explain.dead_end over the lreg dumps of parent and child (the judge worker's
    allocation op, one diagnostic compile per source, cached). A compiler with no dumps gives no signal."""
    from decompnet.app import register_explain
    cache = {}

    def lreg(source):
        if source not in cache:
            try:
                cache[source] = judge.ask({"op": "allocation", "slug": judge.slug, "name": judge.name,
                                           "source": source}).get("lreg") or ""
            except SystemExit:  # the worker's error (no GCC dumps): no signal
                cache[source] = ""
        return cache[source]

    def signal(parent, child):
        return register_explain.dead_end(lreg(parent), lreg(child))
    return signal


def current_name(source, name, vram, asm=""):
    """A source saved before a rename defines the function by an old name (`func_<VRAM>`, or the overlay's
    `func_<VRAM>_code_<SEGMENT>` the target's listing still gives), and the families look the function up by `name`:
    they propose nothing (13 of 34 stalls in the whole-path audit). Rename it, as the app's canonical_source does."""
    return _current_name(source, name, vram, asm)


def generator(judge, name, families=None):
    """`families` (a set of names, None for all): only those families generate. Without it every family ran and the
    others' children were thrown away afterwards: 943 s per step on a 5,820-instruction function for one named family."""
    from decompnet.app import draft_repairs, repair_asm
    vram = (getattr(judge, "request", None) or {}).get("function", {}).get("vram")

    def generate(source):
        if families is None:
            return _generate(source)
        import types

        from decompnet.app import repair_generation
        with repair_generation.session(types.SimpleNamespace(), ("prove_chain", name), None, families):
            return _generate(source)

    def _generate(source):
        source = current_name(source, name, vram, getattr(judge, "asm", "") or "")
        labels = draft_repairs.Labels()
        # as the app gives it to the families: callees and data under the names this source spells
        asm = repair_asm.apply(judge.asm, getattr(judge, "asm_names", {}), source)
        texts = draft_repairs.variants(source, name, judge.arch, asm, judge.compiler["flags"], labels,
                                       limit=None, header=judge.header, tables=getattr(judge, "tables", ()),
                                       callees=getattr(judge, "callees", ""),
                                       entry_scope=getattr(judge, "entry_scope", None),
                                       words=getattr(judge, "words", None))
        found = draft_repairs.pairs(texts, labels)  # every family of a source: --families may name any of them
        if getattr(judge, "addresses", None):
            from decompnet.app import symbol_neighbours
            found = symbol_neighbours.variants(source, name, asm, judge.addresses, judge.header, judge.arch) + found
        from decompnet.app import library_registry
        for helper in library_registry.helpers(source, name):  # the static helpers the target inlines, whole-file children
            labels = draft_repairs.Labels()
            texts = draft_repairs.variants(source, helper, judge.arch, asm, judge.compiler["flags"], labels,
                                           limit=None, header=judge.header, tables=getattr(judge, "tables", ()),
                                           callees=getattr(judge, "callees", ""), words=getattr(judge, "words", None))
            known = set(found)
            found += [pair for pair in draft_repairs.pairs(texts, labels) if pair not in known]
        # The families that read the judge's differing rows (diff_gated_repairs: the Deep Permuter calls them with
        # the candidate's diff) are not in draft_repairs.variants; without them a chain never sees what the permuter's
        # diff-gated lane would offer (boolean_guard_operands' sink, measured_* repairs).
        from decompnet.app import diff_gated_repairs
        _, rows = judge.rows(source) if hasattr(judge, "rows") else (None, [])
        from decompnet.app import spill_slots  # the spilled locals in the order of the target's stack slots
        found += spill_slots.variants(source, name, judge.header, judge.compiler, rows, judge.arch)
        from decompnet.app import register_partition  # the locals the target keeps in one register as one
        found += register_partition.variants(source, name, judge.header, judge.compiler, rows, judge.arch)
        from decompnet.app import local_array_initializers  # the arrays the target copies from .rodata, with their values
        found += local_array_initializers.variants(source, name, getattr(judge, "arrays", None), bool(getattr(judge, "big_endian", True)))
        from decompnet.app import rodata_literal  # the strings it copies with the built-in memcpy
        found += rodata_literal.variants(source, name, getattr(judge, "literals", None))
        from decompnet.app import fence_plans, repair_generation  # the loop fences that give the target's registers
        if judge.arch == "arm" and fence_plans.covers(judge.compiler) and repair_generation.wanted(fence_plans.FAMILY):
            found += fence_plans.safe(source, name, judge.header, judge.compiler, rows)
        seen = set(found)
        try:
            gated = diff_gated_repairs.proposals(
                source, name, judge.header, judge.arch, judge.compiler.get("toolchain", ""), rows, asm,
                jump_tables=getattr(judge, "jump_tables", ()),  # score 1 with no rows: the table's data (linked_switch_labels)
                flags=tuple(judge.compiler["flags"]),
                big_endian=bool(getattr(judge, "big_endian", True)))
        except Exception as error:  # a family's bug must not end a chain
            print(f"note: diff-gated proposals failed ({error})", file=sys.stderr)
            gated = []
        found += [pair for pair in map(tuple, gated) if pair not in seen and not seen.add(pair)]
        # The declared modules that read those rows run in the Deep Permuter's local lane, which the draft pass above
        # is not (stage_vector_subtractions, fold_measured_byte_clamp): ask them too, with the rows.
        from decomprepair import registry
        context = library_registry.draft_context(source, name, judge.header, judge.arch, asm, judge.compiler["flags"],
                                                 getattr(judge, "words", None), getattr(judge, "callees", ""),
                                                 getattr(judge, "tables", ()), rows=rows)
        pinned = {repair.module for repair in library_registry.library_rules()}  # (the package's registry can't run them)
        for repair in library_registry.runnable('local', judge.arch):
            if 'rows' not in getattr(repair, 'needs', ()) or not library_registry.wanted(repair):
                continue
            try:
                run = library_registry.run_rule if repair.module in pinned else registry.run
                measured = run(repair.module, **repair.arguments(context)) or []
            except Exception as error:  # a family's bug must not end a chain
                print(f"note: {repair.module} failed ({error})", file=sys.stderr)
                continue
            found += [pair for pair in map(tuple, measured) if pair not in seen and not seen.add(pair)]
        return found
    return generate


def changed_lines(before, after):
    """The indexes of `before`'s lines that `after` changes, blanks at the ends of a line aside. Lines `after` only
    inserts count as changing the two lines around them."""
    old, new = ([line.strip() for line in text.splitlines()] for text in (before, after))
    # A child changes a few lines: comparing only from the first to the last of them keeps thousands of children cheap.
    head = next((i for i, (a, b) in enumerate(zip(old, new)) if a != b), min(len(old), len(new)))
    tail = next((i for i, (a, b) in enumerate(zip(reversed(old[head:]), reversed(new[head:]))) if a != b),
                min(len(old), len(new)) - head)
    matcher = difflib.SequenceMatcher(None, old[head:len(old) - tail], new[head:len(new) - tail], autojunk=False)
    lines = set()
    for tag, start, end, _, _ in matcher.get_opcodes():
        if tag == "insert":
            lines.update((head + start - 1, head + start))
        elif tag != "equal":
            lines.update(range(head + start, head + end))
    return lines


def near(generate, finished, log=print):
    """`generate`, keeping only the children that change a line where the source still differs from `finished`."""
    def generate_near(source):
        found = list(generate(source))
        wanted = changed_lines(source, finished)
        touched = {}  # several families can propose one child
        for _, child in found:
            if child not in touched:
                touched[child] = bool(wanted & changed_lines(source, child))
        kept = [pair for pair in found if touched[pair[1]]]
        log(f"near: {len(kept)} of {len(found)} children change a line that differs from the finished source")
        return kept
    return generate_near


def settler(judge, generate, name):
    """`prove`'s `settle` for a judge, or None where the compiler's allocator is not one fence_plans replays."""
    from decompnet.app import fence_plans, register_settle, repair_follow
    if judge.arch != "arm" or not fence_plans.covers(judge.compiler):
        return None
    of, measure = repair_follow.generator(generate, name), tolerant(judge.rows, (None, []))
    return register_settle.Settler(of, lambda sources: [measure(one) for one in sources], name, judge.header, judge.compiler)


def follow(source, generate, score, order, name, max_judged=DEFAULT_MAX_JUDGED, log=print):
    """--in-order: the final source of the named families applied in turn, worse steps kept (repair_follow)."""
    from decompnet.app import repair_follow
    final, best, taken, notes = repair_follow.follow(
        source, repair_follow.generator(generate, name), lambda sources: [score(text) for text in sources],
        repair_follow.names(order), max_judged=max_judged or None)
    for note in notes:
        log(note)
    if best is None:
        raise SystemExit("the starting source doesn't compile with the judge: fix that first")
    log(("matched: score 0" if best == 0 else f"final score {best}") + (f" by {' > '.join(step[0] for step in taken)}" if taken else ""))
    return final


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", help="C file to start from (default: the app's saved best)")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--function", required=True)
    ap.add_argument("--families", default="all", help="comma separated family names, or all")
    ap.add_argument("--in-order", action="store_true",
                    help="apply the named families in the order given and keep going when a step scores worse (a beam: "
                         "decompnet.app.repair_follow), instead of the greedy chain; name one twice to apply it twice")
    ap.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    ap.add_argument("--children", type=int, default=DEFAULT_CHILDREN,
                    help="children judged per batch of a step; not a cap (--max-judged)")
    ap.add_argument("--max-judged", type=int, default=DEFAULT_MAX_JUDGED,
                    help=f"variants judged in the whole run (default {DEFAULT_MAX_JUDGED}; 0: no cap)")
    ap.add_argument("--combine", type=int, default=DEFAULT_COMBINE,
                    help="on a stalled step, merge the best K children in pairs and triples (0: off)")
    ap.add_argument("--combine-limit", type=int, default=DEFAULT_COMBINE_LIMIT)
    ap.add_argument("--no-rows", action="store_true", help="rank combinations by total score alone (the older search)")
    ap.add_argument("--lookahead", type=int, default=DEFAULT_LOOKAHEAD,
                    help="on a stalled step, also judge the children of the best N non-improving children (0: off)")
    ap.add_argument("--lookahead-children", type=int, default=DEFAULT_LOOKAHEAD_CHILDREN)
    ap.add_argument("--no-dead-end", action="store_true",
                    help="don't demote children that turn a block-local value global (one extra compile per ranked child)")
    ap.add_argument("--near", metavar="FINISHED.c",
                    help="judge only the children that change a line where the source differs from this finished one")
    ap.add_argument("--out")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--home")
    ap.add_argument("--flags", metavar="'-G0 -mips3 ... -mfp32'",
                    help="judge and propose under these compiler flags instead of the function's own (the toolchain "
                         "stays): the way to ask whether the families reach a match under another profile")
    ap.add_argument("--toolchain", help="judge and propose with this compiler instead of the function's own")
    ap.add_argument("--fp-flip", action="store_true",
                    help="the function's own flags with the other floating-point model: -mfp64 <-> -mfp32 "
                         "(fp_fingerprints.flipped, the profile the Deep Permuter's climb tries)")
    a = ap.parse_args(argv)
    if a.max_judged < 0:
        ap.error("--max-judged takes a number of variants, or 0 for no cap")
    from decompnet.app import repair_rules
    # the home's own rules (add_repair_rule) are the app's too: without DECOMP_REPAIR_RULES this process ran none of them
    repair_rules.configure(a.home or os.environ.get("DECOMP_HOME") or os.path.expanduser(fast_judge.DEFAULT_HOME))
    for note in repair_rules.skipped_notes():  # a rule the pinned library refuses offers no children: say so
        print(f"note: {note}", file=sys.stderr)
    claimlost.warn()  # a lost claim is said first, before minutes of scoring
    if a.source:
        source = Path(a.source).read_text()
    else:
        import judge
        source = judge.App(a.home).function(a.slug, a.function).get("source") or ""
        if not source:
            sys.exit("the app has no saved C for that function: give SOURCE.c")
    finished = Path(a.near).read_text() if a.near else ""  # a wrong path is said before the judge starts
    judge = fast_judge.Judge(a.slug, a.function, home=a.home)
    try:
        if a.toolchain:
            judge.compiler["toolchain"] = a.toolchain
        if a.flags or a.fp_flip or a.toolchain:
            if a.flags or a.fp_flip:
                from decompnet.app import fp_fingerprints
                judge.compiler["flags"] = (a.flags.split() if a.flags
                                           else fp_fingerprints.flipped(judge.compiler["flags"]))
            print(f"profile: {judge.compiler['toolchain']} {' '.join(judge.compiler['flags'])}")
        families = None if a.families == "all" else {f.strip() for f in a.families.split(",") if f.strip()}
        generate = generator(judge, a.function, None if a.list else families)
        if a.near:
            generate = near(generate, finished)
        if a.list:
            counts = {}
            for family, _ in generate(source):
                counts[family] = counts.get(family, 0) + 1
            for family, n in sorted(counts.items(), key=lambda row: (-row[1], row[0])):
                print(f"{n:5}  {family}")
            return
        if a.in_order:
            order = [f.strip() for f in a.families.split(",") if f.strip()]
            final = follow(source, generate, tolerant(judge.score, None), order, a.function, a.max_judged)
            if a.out:
                Path(a.out).write_text(final)
                print(f"final source -> {a.out}")
            return
        # a refused start is still the end (prove says so, after the note naming the judge's error)
        final, _, _ = settled_prove(source, generate, tolerant(judge.score, None), families,
                            a.steps, children=a.children, combine=a.combine, combine_limit=a.combine_limit,
                            rows=None if a.no_rows else tolerant(judge.rows, (None, [])), lookahead=a.lookahead,
                            lookahead_children=a.lookahead_children,
                            rank_signal=None if a.no_dead_end or not a.combine else dead_end_signal(judge),
                            max_judged=a.max_judged, settle=settler(judge, generate, a.function))
        if a.out:
            Path(a.out).write_text(final)
            print(f"final source -> {a.out}")
    finally:
        judge.close()


if __name__ == "__main__":
    main()
