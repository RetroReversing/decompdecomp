"""prove_chain: a helper runs the bounded greedy chain of repair families that hand sessions run with the skill's
prove_chain.py (a whole-path audit matched 11 of 42 stalled functions with the library alone; helpers could try only
one family per compile)."""
import pytest

from decompnet.agents.api import api_tool_schemas
from decompnet.app import prove_chain, tool_policy, tools
from decompnet.network import NetworkError


def test_registered_for_matching_helpers_in_rom_projects():
    assert 'prove_chain' in tools.HANDLERS and 'prove_chain' in tool_policy.MATCHING
    assert 'prove_chain' in tools.JUDGE_TOOLS
    assert 'prove_chain' in tools.tool_names(False) and 'prove_chain' not in tools.tool_names(True)
    assert 'prove_chain' in {t['function']['name'] for t in api_tool_schemas()}


def _scores(table):
    return lambda sources: [table.get(s) for s in sources]


def test_the_chain_takes_the_best_child_of_the_named_families_until_it_matches():
    children = {'a': [('x', 'b'), ('y', 'c')], 'b': [('x', 'd')], 'c': [], 'd': []}
    final, best, taken, _ = prove_chain.chain('a', lambda s: children[s], _scores({'a': 30, 'b': 20, 'c': 25, 'd': 0}))
    assert (final, best) == ('d', 0) and [t[:2] for t in taken] == [('x', 20), ('x', 0)]
    # a family not named is never taken
    final, best, taken, notes = prove_chain.chain('a', lambda s: children[s],
                                                  _scores({'a': 30, 'b': 20, 'c': 25, 'd': 0}), families={'y'})
    assert (final, best) == ('c', 25) and 'no child' in notes[-1]


def test_the_chain_is_bounded():
    many = [('x', f's{i}') for i in range(10)]
    scores = {'a': 30} | {f's{i}': 20 - i for i in range(10)}
    _, best, taken, notes = prove_chain.chain('a', lambda s: many if s == 'a' else [], _scores(scores), children=3)
    assert best == 18 and 'left out' in notes[0]
    _, best, taken, _ = prove_chain.chain('a', lambda s: [('x', s + '+')], lambda ss: [100 - len(s) for s in ss], steps=2)
    assert len(taken) == 2

    def late():
        raise TimeoutError
    _, best, taken, notes = prove_chain.chain('a', lambda s: many, _scores(scores), check=late)
    assert best == 30 and not taken and 'out of time' in notes[0]


def test_a_batch_with_no_improving_child_is_not_a_stall_while_children_are_left_out():
    # the only improving child is number 8 of 10: under children=3 the first batch (s0..s2) stalls, the chain judges on
    many = [('x', f's{i}') for i in range(10)]
    scores = {'a': 30} | {f's{i}': 31 for i in range(10)} | {'s7': 20}
    judged = []

    def score(sources):
        judged.extend(sources)
        return [scores.get(s) for s in sources]
    final, best, taken, notes = prove_chain.chain('a', lambda s: many if s == 'a' else [], score, children=3)
    assert (final, best) == ('s7', 20) and taken[0][0] == 'x'
    assert judged == ['a'] + [f's{i}' for i in range(9)]  # stops after the batch holding the improving child
    assert any('left out' in note for note in notes)
    # nothing improves anywhere: every child is judged once, then the chain ends
    judged.clear()
    flat = {'a': 30} | {f's{i}': 31 for i in range(10)}
    _, best, taken, notes = prove_chain.chain('a', lambda s: many if s == 'a' else [],
                                              lambda ss: judged.extend(ss) or [flat.get(s) for s in ss], children=3)
    assert best == 30 and not taken and len(judged) == 11 and 'no child of 10' in notes[-1]


def _flat(count):
    judged = []

    def score(sources):
        judged.extend(sources)
        return [30 for _ in sources]
    return judged, [('x', f's{i}') for i in range(count)], score


def test_the_cap_ends_the_call_and_says_how_many_children_were_left():
    judged, many, score = _flat(10)
    _, best, taken, notes = prove_chain.chain('a', lambda s: many, score, children=3, max_judged=7)
    assert len(judged) == 1 + 7 and best == 30 and not taken  # the start is not counted
    assert notes == ['step 1: stopped at the cap of 7 judged variants (max_judged): 3 of 10 children left unjudged']
    # the cap counts the whole call, not a step; an improving child found at the cap is still taken
    judged = []
    scores = {'a': 30, 'b': 20}
    children = {'a': [('x', 'b'), ('x', 'c'), ('x', 'd')], 'b': [('x', 'e'), ('x', 'f')]}
    _, best, taken, notes = prove_chain.chain('a', children.get, lambda ss: judged.extend(ss) or
                                              [scores.get(s, 40) for s in ss], children=2, max_judged=2)
    assert best == 20 and len(taken) == 1
    # step 2 starts with the cap spent: its first round (one child of each family) is judged past it, then nothing more
    assert judged == ['a', 'b', 'c', 'e']
    assert notes == ['step 1: stopped at the cap of 2 judged variants (max_judged): 1 of 3 children left unjudged',
                     'step 2: stopped at the cap of 2 judged variants (max_judged): 1 of 2 children left unjudged']
    # a step that ends exactly at the cap has left nothing out
    judged, many, score = _flat(4)
    _, _, _, notes = prove_chain.chain('a', lambda s: many, score, max_judged=4)
    assert not any('cap' in note for note in notes) and 'no child of 4' in notes[-1]


@pytest.mark.parametrize('asked, judged_variants', [(None, 400), (0, 400), (5, 5), (-3, 1), (10_000, 2000)])
def test_a_call_judges_400_variants_unless_the_caller_asks_up_to_the_maximum(monkeypatch, asked, judged_variants):
    from decompnet.app import agent_tokens, judge_pool, refused_calls
    judged, many, score = _flat(2500)

    class Net(_Net):
        def fork_slug(self, slug):
            return False

        def _project(self, slug):
            return {'arch': 'mips'}

        def cfg(self, proj):
            return {}

    class Pool:
        errors = []

        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def judge_many(self, sources, check, chunk):
            return score(sources)

    net = Net(30)
    net._function = lambda function, slug: {'vram': 0, 'best_score': 30}
    monkeypatch.setattr(refused_calls, 'exact', lambda *a: None)   # (this mock has no listing to ask about)
    monkeypatch.setattr(agent_tokens, 'candidate', lambda *a: ('a', 'r'))
    monkeypatch.setattr(prove_chain, 'compiler_for', lambda *a: {'toolchain': 't', 'flags': ''})
    monkeypatch.setattr(prove_chain, 'generator', lambda *a: lambda source: many)
    monkeypatch.setattr(judge_pool, 'JudgePool', Pool)
    out = prove_chain.run(net, None, 's', 'f', 'r', max_judged=asked)
    assert len(judged) == 1 + judged_variants
    assert f'{2500 - judged_variants} of 2500 children left unjudged' in out


class _Net:
    def __init__(self, best):
        self.best = best

    def _function(self, function, slug):
        return {'best_score': self.best}


def test_only_a_final_source_beating_the_saved_best_is_recorded(monkeypatch):
    recorded = []
    monkeypatch.setattr(tools, '_compile', lambda net, agent, slug, function, source: recorded.append(source) or 'ok')
    out = prove_chain.report(_Net(12), None, 's', 'f', 'src', 12, [('x', 12, 3, 3)], [], [])
    assert not recorded and 'nothing saved' in out
    out = prove_chain.report(_Net(12), None, 's', 'f', 'best', 4, [('x', 4, 3, 3)], [], [])
    assert recorded == ['best'] and 'Final 4' in out


@pytest.mark.parametrize('families', [None, ['fam_a']])
def test_an_exact_refused_child_of_the_revision_is_recorded_before_any_step(monkeypatch, families):
    from decompnet.app import agent_tokens, judge_pool, refused_calls
    asked, generated, recorded = [], [], []

    class Net(_Net):
        def fork_slug(self, slug):
            return False

        def _project(self, slug):
            return {'arch': 'mips'}

        def cfg(self, proj):
            return {}

        def _function(self, function, slug):
            return {'vram': 0, 'best_score': 30, 'name': 'f', 'asm': ''}

    class Pool:
        errors = []

        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def judge_many(self, sources, check, chunk):
            return [30] * len(sources)

        def judge_rows_many(self, sources, check, chunk):
            return [None] * len(sources)

    def exact(net, proj, fn, source, score):
        asked.append(source)
        return 'child', 0, [(refused_calls.FAMILY, 0, 1, 1)], []

    monkeypatch.setattr(agent_tokens, 'candidate', lambda *a: ('int f(void){return g(1, 2);}', 'r'))
    monkeypatch.setattr(prove_chain, 'compiler_for', lambda *a: {'toolchain': 't', 'flags': ''})
    monkeypatch.setattr(prove_chain, 'generator', lambda *a: lambda source: generated.append(source) or [])
    monkeypatch.setattr(judge_pool, 'JudgePool', Pool)
    monkeypatch.setattr(refused_calls, 'exact', exact)
    monkeypatch.setattr(tools, '_compile', lambda net, agent, slug, function, source: recorded.append(source) or 'ok')
    out = prove_chain.run(Net(30), None, 's', 'f', 'r', families=families)
    if families:   # named families are what was asked about: nothing else is judged
        assert not asked and not recorded
    else:
        assert recorded == ['child'] and refused_calls.FAMILY in out and not generated


def test_project_mode_says_what_to_use_instead():
    class Fork:
        def _function(self, function, slug):
            return {}

        def fork_slug(self, slug):
            return True
    with pytest.raises(NetworkError, match='try_local_repairs'):
        prove_chain.run(Fork(), None, 's', 'f', 'r')
    assert prove_chain._families('all') is None and prove_chain._families(['a', ' b']) == {'a', 'b'}


def test_a_step_judges_a_few_children_of_every_family_before_it_takes_one():
    # family 'a' fills the first batches with small steps; family 'b' comes last and holds the large one
    many = [('a', f'a{i}') for i in range(20)] + [('b', 'big')]
    scores = {'start': 1030, 'big': 330} | {f'a{i}': 1000 for i in range(20)}
    judged = []

    def score(sources):
        judged.extend(sources)
        return [scores.get(s) for s in sources]
    final, best, taken, _ = prove_chain.chain('start', lambda s: many if s == 'start' else [], score, children=3,
                                              max_judged=10)
    assert (final, best, taken[0][0]) == ('big', 330, 'b') and len(judged) <= 1 + 10


def test_the_survey_puts_each_familys_first_few_first_and_never_cuts_its_first_round():
    options = [('a', f'a{i}') for i in range(6)] + [('b', 'b0'), ('c', 'c0')]
    ordered, count = prove_chain.survey(options, float('inf'))
    assert [c for _, c in ordered[:count]] == ['a0', 'b0', 'c0', 'a1', 'a2'] and sorted(ordered) == sorted(options)
    assert prove_chain.first_round(ordered) == 3
    assert prove_chain.survey(options, 400)[1] == 5
    assert prove_chain.survey(options, 8)[1] == 4  # half of what is left
    assert prove_chain.survey(options, 4)[1] == 3  # never under one per family
    assert prove_chain.survey(options, 2)[1] == 3  # not even past the cap: the first round is what the cap never cuts
    assert prove_chain.survey(options, 0)[1] == 3


def test_a_weak_improvement_waits_for_the_rest_of_the_small_families():
    # a near-miss at 360: 330 from the survey was taken, and the 7th of 16 children of another family (40) was never judged
    small = [('orders', f'o{i}') for i in range(16)]
    large = [('ladder', f'l{i}') for i in range(prove_chain.SMALL + 10)]
    options = [*large, *small, ('carrier', 'c')]
    ordered, first = prove_chain.survey(options, float('inf'))
    assert [c for _, c in ordered[first:prove_chain.second_look(ordered, first)]] == [f'o{i}' for i in range(3, 16)]
    scores = {'a': 360, 'c': 330, 'o6': 40}
    judged = []

    def score(sources):
        judged.extend(sources)
        return [scores.get(s, 360) for s in sources]
    generate = lambda s: options if s == 'a' else []  # noqa: E731
    assert prove_chain.chain('a', generate, score, children=4)[:2] == ('o6', 40)
    assert 'l5' not in judged  # (the large family's rest is still left out)
    # the cap does not pay for it, and one weak step a call gets it
    assert prove_chain.chain('a', generate, score, children=4, max_judged=7)[:2] == ('o6', 40)
    slow = {'a': options, 'c': [('carrier', 'd'), *((f, c + '-') for f, c in small)]}
    scores |= {'o6': 360, 'd': 325, 'o6-': 40}
    assert prove_chain.chain('a', lambda s: slow.get(s, []), score, children=4)[:2] == ('d', 325)
    assert prove_chain.chain('a', generate, score, children=4, look=0)[:2] == ('c', 330)
    scores['c'] = 200  # (a strong one is taken after the survey, as before)
    judged.clear()
    assert prove_chain.chain('a', generate, score, children=4)[:2] == ('c', 200) and 'o6' not in judged


def test_a_step_after_one_that_spent_the_cap_still_judges_one_child_of_every_family():
    # Three matchers on one IDO -O1 game: `--families all` stopped at the cap without judging the family that closed
    # the function. Step 1 stalls until its last child (the cap's last variant); step 2's closing family comes last.
    first = [('a', f'a{i}') for i in range(10)]
    second = [(f'f{i}', f'f{i}') for i in range(5)] + [('closing', 'done')]
    scores = {'start': 60, 'a9': 50, 'done': 0} | {f'a{i}': 70 for i in range(9)} | {f'f{i}': 55 for i in range(5)}
    judged = []

    def score(sources):
        judged.extend(sources)
        return [scores.get(s) for s in sources]
    final, best, taken, notes = prove_chain.chain('start', lambda s: {'start': first, 'a9': second}.get(s, []), score,
                                                  children=3, max_judged=10)
    assert (final, best) == ('done', 0) and [t[0] for t in taken] == ['a', 'closing']
    assert len(judged) == 1 + 10 + 6  # one round (six families) past the cap, no more
    # a further step does not start once a first round went past the cap
    third = {'start': first, 'a9': second[:-1] + [('closing', 'half')], 'half': [('x', 'done')]}
    scores['half'] = 20
    judged.clear()
    _, best, taken, notes = prove_chain.chain('start', lambda s: third.get(s, []), score, children=3, max_judged=10)
    assert best == 20 and len(taken) == 2 and notes[-1].startswith('step 3: not started: the cap of 10')


def test_a_source_saved_under_an_older_name_is_proposed_under_the_current_one():
    """The overlay functions of a ROM are `func_<VRAM>_code_<SEGMENT>`, which only `func_<VRAM>` was checked against: 9 of
    20 near-misses of one IDO game offered no child at all. The listing's glabel and the function's recorded names count."""
    asm = 'glabel func_80001000_code_80000F00\n/* 0 80001000 00851021 */  addu       $v0, $a0, $a1\n'
    meta = {'naming': {'original_name': 'old_name', 'previous_name': 'storePair'}}
    assert prove_chain.old_names('storePair', 0x80001000, asm, meta) == ['func_80001000', 'func_80001000_code_80000F00',
                                                                         'old_name']
    source = 'void func_80001000_code_80000F00(int a) { g(a); }\n'
    assert prove_chain.current_name(source, 'storePair', 0x80001000, asm) == 'void storePair(int a) { g(a); }\n'
    assert prove_chain.current_name('void old_name(int a) { }\n', 'storePair', 0x80001000, '', meta) == \
        'void storePair(int a) { }\n'
    assert prove_chain.current_name(source, 'storePair', 0x80001000) == source  # nothing says it is the same function
    assert prove_chain._meta({'meta': '{"naming": {"original_name": "x"}}'}) == {'naming': {'original_name': 'x'}}


def test_the_static_helpers_the_target_inlines_are_asked_for_too(monkeypatch):
    from types import SimpleNamespace

    from decompnet.app import draft_repairs
    asked = []

    def variants(source, name, arch, asm, flags, labels, **options):
        asked.append((name, options['entry_scope']))
        return []
    monkeypatch.setattr(draft_repairs, 'variants', variants)
    monkeypatch.setattr(draft_repairs, 'pairs', lambda texts, labels: [('statement_slide', f'child of {asked[-1][0]}'), ('any', 'the same')])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr(draft_repairs.promoted_entry_repairs, 'scope', lambda *a: 'scope')
    monkeypatch.setattr(draft_repairs.capture_followup_repairs, 'callee_evidence', lambda *a: '')
    generate = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'mips'},
                                     {'name': 'f', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}, [])
    source = ('static inline void set(int *p) {\n    *p = 1;\n}\nstatic void unused(void) {\n}\n'
              'void f(int *p) {\n    set(p);\n}\n')
    # the function's own first, then the helper it calls; a child both offer comes once
    assert generate(source) == [('statement_slide', 'child of f'), ('any', 'the same'), ('statement_slide', 'child of set')]
    assert asked == [('f', 'scope'), ('set', None)]
