"""The shape of the C first (app/structure_climb.py): two N64 drafts whose every rule existed stalled at 2495 and 2042 of a
capped chain, which took one child a step among 700; several children a step, the shape rules alone and a few worse steps
reach 60 and 0."""
import importlib.util
import time
import types
from pathlib import Path

import pytest

from decompnet.app import deep_permuter, prove_chain, repair_companions, repair_generation, structure_climb
from decompnet.app.repair_follow import generator

sc = structure_climb
START = 'a = 1;\nb = 2;\nc = 3;\n'


@pytest.fixture(autouse=True)
def shape_families(monkeypatch):
    monkeypatch.setattr(structure_climb, 'families', lambda: frozenset({'one', 'two', 'three', 'turn'}))


def edit(old, new):
    return lambda text: [text.replace(old, new)] if old in text else []


def library(rules):
    return lambda source: [(family, child) for family, rule in rules for child in rule(source)]


def judge(value):
    judged = []

    def score(sources):
        judged.extend(sources)
        return [value(source) for source in sources]
    return judged, score


def climb(rules, score, **more):
    return sc.Climb(generator(library(rules), 'f').pairs, score, **more)


def test_a_step_takes_every_improving_child_that_still_helps():
    _, score = judge(lambda text: 1000 - 300 * ('a = 9' in text) - 200 * ('b = 9' in text) + 100 * ('b = 9' in text and 'c = 9' in text)
                     - 50 * ('c = 9' in text))
    rules = [('one', edit('a = 1', 'a = 9')), ('two', edit('b = 2', 'b = 9')), ('three', edit('c = 3', 'c = 9'))]
    found = climb(rules, score).step(START, 1000)
    assert found == (500, 'one+two', 'a = 9;\nb = 9;\nc = 3;\n')  # c helps alone, and not beside b


def test_children_that_touch_the_same_text_are_alternatives():
    judged, score = judge(lambda text: 5 if 'a = 9' in text else 7)
    assert sc.stack(START, [(7, 'two', START.replace('a = 1', 'a = 8')), (5, 'one', START.replace('a = 1', 'a = 9'))], score) == (
        5, 'one', START.replace('a = 1', 'a = 9'), 0)
    assert not judged


def test_a_worse_child_is_followed_and_the_first_better_end_taken():
    scores = {START: 1000, START.replace('a = 1', 'a = 5'): 1200, START.replace('a = 1', 'a = 6'): 30}
    _, score = judge(lambda text: scores.get(text, 5000))
    rules = [('turn', edit('a = 1', 'a = 5')), ('one', edit('a = 5', 'a = 6')), ('two', edit('c = 3', 'c = 8'))]
    source, best, path = climb(rules, score).run(START, 1000)
    assert best == 30 and 'a = 6' in source and path == [('turn', 1200), ('one', 30)]
    assert climb(rules, score).run(START, 1000, detours=False)[1:] == (1000, [])


def test_the_climb_is_bounded_and_keeps_what_it_had_when_the_time_ends():
    judged, score = judge(lambda text: 1000)
    many = [('one', lambda text: [text + str(k) for k in range(9)]), ('two', edit('a', 'b'))]
    climb(many, score).run(START, 1000)
    assert len(judged) == sc.SITES + 1  # of a family with many sites, the first few
    judged.clear()
    climb(many, score, left=2).run(START, 1000)
    assert len(judged) == 2 and judged[1] == START.replace('a', 'b')  # one of every family before a second

    calls = []

    def check():
        calls.append(1)
        if len(calls) > 1:
            raise TimeoutError
    _, score = judge(lambda text: 900 if 'a = 9' in text else 1000)
    assert climb([('one', edit('a = 1', 'a = 9'))], score, check=check).run(START, 1000)[1] == 900


@pytest.mark.parametrize('declaration, added', [
    ('extern volatile s8 D_80001000[];', True), ('typedef struct { volatile s16 m; } T;', True),
    ('*(volatile u8 *) 0x80001000 = 1;', True), ('*(volatile u32 *) 0xA4040010 = 1;', False),
    ('*(volatile u16 *) 0x04000000 = 1;', False), ('extern volatile u32 D_A4040010;', False), ('extern s8 D_80001000[];', False)])
def test_volatile_counts_on_ordinary_memory_only(declaration, added):
    assert sc.added_volatile(START, declaration + '\n' + START) is added


def test_a_chain_takes_a_volatile_child_only_when_nothing_else_improves(monkeypatch):
    monkeypatch.setattr(structure_climb, 'families', frozenset)
    volatile = 'extern volatile s8 D_80001000;\n' + START
    plain = START.replace('a = 1', 'a = 9')
    final, best, *_ = prove_chain.chain(START, lambda s: [('v', volatile), ('p', plain)] if s == START else [],
                                        lambda many: [{START: 900, volatile: 100, plain: 800}[s] for s in many])
    assert (final, best) == (plain, 800)
    final, best, *_ = prove_chain.chain(START, lambda s: [('v', volatile), ('p', plain)] if s == START else [],
                                        lambda many: [{START: 900, volatile: 100, plain: 950}[s] for s in many])
    assert (final, best) == (volatile, 100)


def test_a_literal_is_paired_with_every_other_family_at_a_stall(monkeypatch):
    monkeypatch.setattr(structure_climb, 'families', frozenset)
    rules = [('float_literal_global', edit('a = 1', 'a = 1.5f')), ('arms', edit('c = 3', 'c = 4'))]
    both = START.replace('a = 1', 'a = 1.5f').replace('c = 3', 'c = 4')
    final, best, taken, _ = prove_chain.chain(START, library(rules), lambda many: [0 if s == both else 10 if s == START else 20 for s in many])
    assert (final, best) == (both, 0) and taken[0][0] == 'float_literal_global+arms'


def test_the_chain_climbs_first_and_the_climb_counts_against_the_cap():
    judged, score = judge(lambda text: 1000 - 400 * ('a = 9' in text))
    _, best, taken, _ = prove_chain.chain(START, library([('one', edit('a = 1', 'a = 9'))]), score, max_judged=10)
    assert best == 600 and taken[0][:2] == ('one', 600) and len(judged) <= 11
    judged.clear()  # near the match the order of the search is the older one
    prove_chain.chain(START, library([('one', edit('a = 1', 'a = 9'))]), lambda many: score(many) and [repair_companions.NEAR] * len(many))
    assert len(judged) == 2


def test_the_families_are_the_rules_that_write_a_shape():
    assert not any(sc.LEVERS.search(name) for name in ('m2c_counter_step_temp_in_place', 'goto_draft_restructured', 'typed_draft'))
    assert all(sc.LEVERS.search(name) for name in ('loop_ref_weight_fence', 'narrow_widening', 'mined_31efa6a92a19', 'volatile_record_members'))


def test_a_stage_key_tells_every_argument_apart():
    state = repair_generation.State({}, ('scope',), None, set())
    long = 'x' * 300
    keys = [repair_generation._key(state, edit, args, kwargs) for args, kwargs in (
        ((long,), {}), ((long + 'y',), {}), ((), {'source': long}), ((), {'header': long}), (('short',), {}))]
    assert len(set(keys)) == 5 and keys[0] == repair_generation._key(state, edit, ('x' * 300,), {})
    other = repair_generation.State({}, ('another',), None, set())
    assert repair_generation._key(other, edit, (long,), {}) != keys[0]


def test_the_deep_permuter_climbs_once_for_a_source(monkeypatch):
    from decompnet.app import judge_pool, store_order_climb
    better, saved, scored = START.replace('a = 1', 'a = 9'), {}, []
    monkeypatch.setattr(prove_chain, 'generator', lambda *_: library([('one', edit('a = 1', 'a = 9'))]))
    monkeypatch.setattr(deep_permuter, '_candidate_source', lambda fn, best: START)
    monkeypatch.setattr(deep_permuter, 'compiler_for', lambda *_: {'toolchain': 't', 'flags': '-O2'})
    monkeypatch.setattr(store_order_climb, '_scope', lambda *_: 'scope')
    monkeypatch.setattr(store_order_climb, '_read', lambda net, proj, fn, key: saved.get(key))
    monkeypatch.setattr(store_order_climb, '_write', lambda net, proj, fn, key, outcome, record, reason: saved.update({key: record}))

    class Pool:
        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def judge_many(self, sources, check):
            return [500 if s == better else 1000 for s in sources]
    monkeypatch.setattr(judge_pool, 'JudgePool', Pool)
    search = types.SimpleNamespace(
        net=types.SimpleNamespace(cfg=lambda proj: {}), limit=100, tested=0, deadline=time.monotonic() + 3600, log=lambda text: None,
        check=lambda: None, STRUCTURE_JUDGED=300, STRUCTURE_SECONDS=240,
        _first_better=lambda agent, proj, fn, source, candidates, best, fork: scored.append(candidates) or 500)
    fn = {'name': 'f', 'vram': 0}
    climbs = deep_permuter.Search.structure_pass
    assert climbs(search, None, {'slug': 's'}, fn, 1000, None) == 500 and scored == [[('one', better)]] and search.tested == 1
    assert climbs(search, None, {'slug': 's'}, fn, 1000, None) == 1000 and len(scored) == 1  # the same source again
    assert climbs(search, None, {'slug': 's'}, fn, repair_companions.NEAR, None) == repair_companions.NEAR


def test_the_skill_s_own_chain_climbs_too(monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / '.claude/skills/match-function/scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('prove_chain_script', scripts / 'prove_chain.py')
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    rules = [('one', edit('a = 1', 'a = 9')), ('two', edit('b = 2', 'b = 9'))]
    done = 'a = 9;\nb = 9;\nc = 3;\n'
    final, best, _ = script.prove(START, library(rules), lambda s: 1000 - 500 * ('a = 9' in s) - 500 * ('b = 9' in s), None,
                                  log=lambda line: None)
    assert (final, best) == (done, 0)


def test_a_stalled_chain_goes_on_from_m2c_s_spelling_undone(monkeypatch):
    # worse with either rule for m2c's spelling, and 0 only with both and a repair the climb does not make
    monkeypatch.setattr(structure_climb, 'families', lambda: frozenset({'m2c_first', 'm2c_second'}))
    rules = [('m2c_first', edit('a = 1', 'a = 9')), ('m2c_second', edit('b = 2', 'b = 9')), ('last', edit('c = 3', 'c = 9'))]
    value = {(1, 0, 0): 1500, (0, 1, 0): 1400, (1, 1, 0): 1600, (1, 1, 1): 0}

    def judge_one(text):
        return value.get(('a = 9' in text, 'b = 9' in text, 'c = 9' in text), 1000 if text == START else 5000)
    final, best, taken, _ = prove_chain.chain(START, library(rules), lambda many: list(map(judge_one, many)), max_judged=2000)
    assert best == 0 and final == 'a = 9;\nb = 9;\nc = 9;\n' and [row[0] for row in taken] == ['m2c_second+m2c_first', 'last']
    assert prove_chain.chain(START, library(rules), lambda many: list(map(judge_one, many)), max_judged=2000, shapes=False)[1] == 1000


def test_a_small_call_s_climb_that_finds_nothing_costs_its_cap_nothing(monkeypatch):
    # (three shape repairs that never help, judged after the first step, took the variants the second step needed)
    monkeypatch.setattr(structure_climb, 'families', lambda: frozenset({'one', 'two', 'three'}))
    rules = [('first', edit('a = 1', 'a = 9')), *((name, lambda text, name=name: [text + name] if 'a = 9' in text and 'b = 9' not in text
                                                  and name not in text else []) for name in ('one', 'two', 'three')),
             ('last', edit('b = 2', 'b = 9'))]
    judged, score = judge(lambda text: 1000 - 300 * ('a = 9' in text) - 300 * ('b = 9' in text) + 50 * ('one' in text or 'two' in text
                                                                                                   or 'three' in text))
    assert prove_chain.chain(START, library(rules), score, max_judged=20)[1] == 400
    assert len(judged) <= 1 + 20 + structure_climb.SITES * 3
