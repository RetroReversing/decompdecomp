"""prove_chain's `in_order`: named repairs applied in the order given, kept when a step scores worse (app/repair_follow.py)."""
import pytest

from decompnet.app import prove_chain, repair_follow
from decompnet.network import NetworkError

# invented sources: each repair exists only after the one before it, and each step but the last scores worse
SCORES = {'start': 570, 'guard': 970, 'guard cursor': 940, 'guard cursor fold': 0, 'small': 560}
CHILDREN = {('start', 'turn_guard'): ['guard'], ('guard', 'step_cursor'): ['guard cursor'],
            ('guard cursor', 'fold'): ['guard cursor fold'], ('start', 'tidy'): ['small'], ('start', 'broken'): ['bad']}


def generate(source, family):
    return CHILDREN.get((source, family), [])


def score(sources):
    return [SCORES.get(source) for source in sources]


def test_an_order_whose_steps_score_worse_is_followed_to_the_match():
    final, best, taken, _ = repair_follow.follow('start', generate, score, ['turn_guard', 'step_cursor', 'fold'])
    assert (final, best) == ('guard cursor fold', 0)
    assert [(family, value) for family, value, _, _ in taken] == [('turn_guard', 970), ('step_cursor', 940), ('fold', 0)]
    # the greedy chain over the same families never takes the first step
    every = lambda source: [(family, child) for (parent, family), kids in CHILDREN.items() if parent == source  # noqa: E731
                            for child in kids]
    assert prove_chain.chain('start', every, score, {'turn_guard', 'step_cursor', 'fold'})[1] == 570


def test_the_best_source_seen_is_the_answer_not_the_last():
    final, best, taken, _ = repair_follow.follow('start', generate, score, ['turn_guard', 'step_cursor'])
    assert (final, best, taken) == ('start', 570, [])


def test_a_family_with_no_child_is_passed_over_and_said():
    final, best, _, notes = repair_follow.follow('start', generate, score,
                                                 ['absent', 'broken', 'turn_guard', 'step_cursor', 'fold'])
    assert best == 0 and final == 'guard cursor fold'
    assert 'absent: no child here, passed over' in notes and 'broken: no child compiled, passed over' in notes


def test_the_beam_carries_more_than_the_best_child():
    def two(source, family):
        return {('start', 'a'): ['x', 'y'], ('y', 'b'): ['y2']}.get((source, family), [])
    values = {'start': 10, 'x': 11, 'y': 12, 'y2': 0}
    assert repair_follow.follow('start', two, lambda s: [values[x] for x in s], ['a', 'b'])[:2] == ('y2', 0)


def test_the_bound_on_compiles_holds():
    judged = []

    def many(source, family):
        return [f'{source}/{family}{number}' for number in range(50)]

    def count(sources):
        judged.extend(sources)
        return [100] * len(sources)
    repair_follow.follow('s', many, count, ['a', 'b', 'c'])
    assert len(judged) == 1 + repair_follow.CHILDREN * (1 + 2 * repair_follow.WIDTH)
    judged.clear()
    _, _, _, notes = repair_follow.follow('s', many, count, ['a', 'b', 'c'], max_judged=8)
    assert len(judged) == 1 + 8 and any('cap of 8' in note and '1 later' in note for note in notes)


def test_out_of_time_keeps_what_was_found():
    calls = []

    def check():
        calls.append(1)
        if len(calls) > 1:
            raise TimeoutError
    final, best, _, notes = repair_follow.follow('start', generate, score, ['tidy', 'turn_guard'], check)
    assert (final, best) == ('small', 560) and 'out of time' in notes[-1]


def test_names_keep_their_order_and_repeats_and_must_be_given():
    assert repair_follow.names('b, a b') == ['b', 'a', 'b']
    for missing in (None, '', 'all', ['all']):
        with pytest.raises(NetworkError, match='named families'):
            repair_follow.names(missing)
    with pytest.raises(NetworkError, match='at most'):
        repair_follow.names(['f'] * (repair_follow.MAX_FAMILIES + 1))


def test_only_the_named_family_generates():
    from decompnet.app import repair_generation
    asked = []

    def every(source):
        asked.append(set(repair_generation.ACTIVE.get().families))
        return [('one', 'a'), ('two', 'b')]
    assert repair_follow.generator(every, 'f')('source', 'two') == ['b'] and asked == [{'two'}]


def test_the_tool_follows_the_order_and_saves_only_what_beats_the_saved_best(monkeypatch):
    from contextlib import nullcontext

    from decompnet.app import agent_tokens, judge_pool, native_agent_judge, tools

    class Pool:
        errors = ()

        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def judge_many(self, sources, check, chunk):
            return score(sources)

    class Net:
        def _function(self, function, slug):
            return {'vram': 0, 'best_score': 570, 'name': 'f'}

        def fork_slug(self, slug):
            return None

        def _project(self, slug):
            return {}

        def cfg(self, proj):
            return {}
    recorded = []
    every = lambda source: [(family, child) for (parent, family), kids in CHILDREN.items() if parent == source  # noqa: E731
                            for child in kids]
    monkeypatch.setattr(agent_tokens, 'candidate', lambda *a: ('start', 'r'))
    monkeypatch.setattr(prove_chain, 'compiler_for', lambda *a: {'toolchain': 't', 'flags': ''})
    monkeypatch.setattr(prove_chain, 'generator', lambda *a: every)
    monkeypatch.setattr(native_agent_judge, 'session', lambda *a: nullcontext(None))
    monkeypatch.setattr(judge_pool, 'JudgePool', Pool)
    monkeypatch.setattr(tools, '_compile', lambda net, agent, slug, function, source: recorded.append(source) or 'ok')
    families = ['turn_guard', 'step_cursor', 'fold']
    assert 'no child of' in prove_chain.run(Net(), None, 's', 'f', 'r', families) and not recorded
    out = prove_chain.run(Net(), None, 's', 'f', 'r', families, in_order=True)
    assert recorded == ['guard cursor fold'] and 'in the order given' in out and 'step 2  step_cursor  -> 940' in out
    assert 'nothing saved' in prove_chain.run(Net(), None, 's', 'f', 'r', families[:2], in_order=True)
    with pytest.raises(NetworkError, match='named families'):
        prove_chain.run(Net(), None, 's', 'f', 'r', in_order=True)
