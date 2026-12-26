"""The right instructions through worse scores, their registers settled after (register_settle.py, fence_plans.py). Made-up C."""
import importlib.util
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import toolchains
from decompnet.app import deep_permuter, fence_plans, local_experiments, prove_chain, register_settle

PREPARING, FORM = register_settle.PREPARE[0], register_settle.FORMS[0]
ORDER, REGISTER = ('o', 'a', 'b'), ('r', 'a', 'c')
# 35 -> 4665 -> 900 -> 0: only the last step improves, and the greedy chain sees none of it
CODE = {'start': (35, [ORDER] * 4), 'prepared': (4665, [ORDER] * 9), 'spelled': (900, [REGISTER] * 30), 'plain': (400, [ORDER] * 6),
        'fenced': (0, [])}
CHILDREN = {('start', PREPARING): ['prepared'], ('prepared', FORM): ['spelled'], ('start', FORM): ['plain']}


def of(source, family):
    return CHILDREN.get((source, family), [])


def plans(source, rows):
    return [('fence_depth_plan', 'fenced')] if source == 'spelled' else []


def judge(sources):
    return [CODE[one] for one in sources]


def generate(source):
    return [(family, child) for (parent, family), children in CHILDREN.items() if parent == source for child in children]


def settle(source, limit=register_settle.JUDGED):
    return register_settle.search(source, of, judge, plans, lambda one: [], limit)


def scores(sources):
    return [CODE[one][0] for one in sources]


def test_the_child_with_the_fewest_other_rows_is_settled_whatever_it_scores():
    family, child, score, judged = settle('start')
    assert (family, child, score) == (f'{PREPARING}+{FORM}+fence_depth_plan', 'fenced', 0) and judged == 5


def test_it_keeps_to_its_cap_and_asks_nothing_where_no_spelling_is_offered():
    assert settle('start', 2) == (None, None, None, 2)
    assert register_settle.search('prepared', lambda *a: [], judge, plans, lambda one: []) == (None, None, None, 0)


def test_one_more_fence_finishes_what_the_plans_leave(monkeypatch):
    monkeypatch.setitem(CODE, 'fenced', (25, [REGISTER]))
    monkeypatch.setitem(CODE, 'last', (0, []))
    found = register_settle.search('start', of, judge, plans, lambda one: [('deep_statement_fence', 'last')] if one == 'fenced' else [])
    assert found[:3] == (f'{PREPARING}+{FORM}+fence_depth_plan+deep_statement_fence', 'last', 0)


@pytest.fixture
def script():
    path = Path(__file__).parents[1] / '.claude/skills/match-function/scripts/prove_chain.py'
    spec = importlib.util.spec_from_file_location('skill_prove_chain', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_both_chains_reach_what_no_improving_step_leads_to(script):
    assert prove_chain.settled_chain('start', generate, scores)[1] == 35
    final, best, taken, _ = prove_chain.settled_chain('start', generate, scores, settle=settle)
    assert (final, best, len(taken)) == ('fenced', 0, 1)
    assert prove_chain.settled_chain('start', generate, scores, families={FORM}, settle=settle)[1] == 35  # (named: only those)
    final, best, _ = script.settled_prove('start', generate, lambda s: CODE[s][0], None, log=lambda line: None, settle=settle)
    assert (final, best) == ('fenced', 0)


def test_a_small_gain_is_the_answer_only_when_the_chain_ends_higher(monkeypatch, script):
    """A settled 1990 of 3495 taken at once cost a chain that reached 595 by itself."""
    def small(source):
        return 'x', 'fenced', 30, 4
    monkeypatch.setitem(CODE, 'fenced', (30, [REGISTER]))

    def ends():
        return (prove_chain.settled_chain('start', generate, scores, settle=small)[:3],
                script.settled_prove('start', generate, lambda s: CODE[s][0], None, log=lambda line: None, settle=small))
    app, skill = ends()
    assert app == ('fenced', 30, [('x', 30, 4, 4)]) and skill == ('fenced', 30, [('x', 30)])
    monkeypatch.setitem(CODE, 'plain', (5, [REGISTER]))
    app, skill = ends()
    assert app[:2] == skill[:2] == ('plain', 5)


def test_the_chain_goes_on_from_a_large_gain_with_what_is_left(monkeypatch, script):
    monkeypatch.setitem(CODE, 'fenced', (10, [REGISTER]))
    monkeypatch.setitem(CODE, 'last', (0, []))
    monkeypatch.setitem(CHILDREN, ('fenced', 'one_step'), ['last'])

    def large(source):
        return 'x', 'fenced', 10, 4
    final, best, taken, _ = prove_chain.settled_chain('start', generate, scores, settle=large, max_judged=5)
    assert (final, best, [step[0] for step in taken]) == ('last', 0, ['x', 'one_step'])
    final, best, taken = script.settled_prove('start', generate, lambda s: CODE[s][0], None, log=lambda line: None, settle=large)
    assert (final, best, taken) == ('last', 0, [('x', 10), ('one_step', 0)])


WRITTEN = {('start', register_settle.WRITTEN_OUT[0]): ['listing']}


def written_out(source, rows=5, plans=None):
    def judged(sources):
        return [{'listing': (900, [ORDER] * rows + [REGISTER]), 'fenced': (0, [])}.get(one, (5, [ORDER])) for one in sources]
    return register_settle.written_out(source, lambda s, family: WRITTEN.get((s, family), []), judged,
                                       plans or (lambda one, rows, most: [('fence_depth_plan', 'worse'), ('fence_depth_plan', 'fenced')]))


def test_the_listing_written_out_is_the_answer_only_when_exact():
    assert written_out('start') == ('thumb_register_transcription+fence_depth_plan', 'fenced', 0, 3)
    # rows that are no register's do not stop it: many of them follow from the registers
    assert written_out('start', rows=register_settle.OTHERS * 4)[2] == 0
    # a function's length does: each compile takes longer and there are more of them
    assert written_out('start', rows=register_settle.WRITTEN_ROWS) == (None, None, None, 1)
    assert written_out('plain') == (None, None, None, 0)


def test_only_the_first_plans_of_the_listing_take_a_long_function():
    asked = []

    def plans(one, rows, most):
        asked.append(most)
        return [('fence_depth_plan', 'worse')] if len(asked) == 1 else []
    assert written_out('start', plans=plans) == (None, None, None, 2)
    assert asked == [register_settle.WRITTEN_FIRST, register_settle.WRITTEN_PLACES]


def test_the_callers_deadline_ends_the_compiles_of_a_plan(monkeypatch):
    compiled = []

    class Dumps:
        def __init__(self, *_):
            pass

        def of(self, source):
            compiled.append(source)
            time.sleep(0.005)  # a compile takes 0.1 s: without any time the workers are done before the first look
            return ['', '', '']
    monkeypatch.setattr(fence_plans, 'Dumps', Dumps)
    monkeypatch.setattr(fence_plans, 'library', lambda function, source, *_: [['statement', 0, 1]] * 500 if function == 'sites' else 'fenced')

    def late():
        if len(compiled) > 5:
            raise TimeoutError
    settle = register_settle.Settler(None, None, 'f', '', {'toolchain': 'old_agbcc'}, late)
    with pytest.raises(TimeoutError):
        settle.plans('start', [REGISTER], most=640)
    assert len(compiled) < 50
    # anything else that goes wrong is one lead less
    monkeypatch.setattr(fence_plans, 'library', lambda function, *_: 1 / 0)
    assert settle.plans('start', [REGISTER], most=640) == []


def test_the_chains_ask_for_it_last(script):
    class Settle:
        asked = 0

        def __call__(self, source):
            return None, None, None, 0

        def written_out(self, source):
            self.asked += 1
            return written_out(source)
    found = Settle()
    final, best, taken, notes = prove_chain.settled_chain('start', generate, scores, settle=found)
    assert (final, best, len(taken)) == ('fenced', 0, 1) and 'polish' in notes[-1]
    assert script.settled_prove('start', generate, lambda s: CODE[s][0], None, log=lambda line: None, settle=found)[:2] == ('fenced', 0)
    assert found.asked == 2
    prove_chain.settled_chain('start', generate, scores, families={FORM}, settle=found)  # named families: only those
    prove_chain.settled_chain('fenced', generate, scores, settle=found)  # exact already
    assert found.asked == 2


def test_the_deep_permuter_judges_what_it_found_again(monkeypatch):
    profile = {'toolchain': 'old_agbcc', 'flags': ['-O2']}
    monkeypatch.setattr(deep_permuter, 'compiler_for', lambda *a: profile)
    monkeypatch.setattr(prove_chain, 'generator', lambda *a: generate)
    monkeypatch.setattr(register_settle, 'settler', lambda net, proj, fn, generate, judge, check: settle)
    lines = []
    search = SimpleNamespace(net=SimpleNamespace(cfg=lambda proj: {}), limit=100, tested=0, deadline=float('inf'), check=lambda: None,
                             log=lines.append, _first_better=lambda agent, proj, fn, source, found, best, fork: (source, found, best))
    fn = {'id': 1, 'name': 'f', 'vram': 0, 'best_source': 'start', 'best_score': 35, 'matched_source': None, 'seed': None, 'status': 'open'}
    source, found, best = deep_permuter.Search.register_settle_pass(search, None, {'slug': 's'}, fn, 35, None)
    assert (source, found[0][1], best, search.tested) == ('start', 'fenced', 35, 1) and '35 to 0' in lines[0]
    assert deep_permuter.Search.register_settle_pass(search, None, {'slug': 's'}, fn, 35, 'fork') == 35


def test_other_compilers_have_no_settler(monkeypatch):
    monkeypatch.setattr(fence_plans, 'profile_of', lambda *a: {'toolchain': 'gcc2.8.1'})
    net = SimpleNamespace(_context=lambda *a: None)
    fn = {'unit': '', 'name': 'f', 'vram': 0}
    assert register_settle.settler(net, {'id': 1, 'arch': 'arm'}, fn, generate, judge) is None
    assert register_settle.settler(net, {'id': 1, 'arch': 'mips'}, fn, generate, judge) is None
    assert fence_plans.measured(net, {'id': 1, 'arch': 'arm'}, fn, 'start') == []


def test_plans_are_asked_only_when_registers_are_what_is_left():
    assert fence_plans.worth([REGISTER, ORDER]) and not fence_plans.worth([ORDER]) and not fence_plans.worth([REGISTER, *[ORDER] * 3])
    assert fence_plans.other_rows([('', 'a', 'a'), REGISTER, ORDER, ('|', 'a', 'b')]) == 2


def test_every_search_asks_for_the_plans(monkeypatch):
    assert fence_plans.FAMILY in local_experiments.FAMILIES
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    monkeypatch.setattr(fence_plans, 'measured', lambda *a: [(fence_plans.FAMILY, 'child')])
    fn = {'name': 'f', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}
    ask = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'arm'}, fn, [])
    assert (fence_plans.FAMILY, 'child') in ask('void f(void) {\n}\n')


def test_the_compiler_is_read_and_its_plans_compile(tmp_path):
    from decompnet import compiler, project
    if not toolchains.installed('old_agbcc'):
        pytest.skip('old_agbcc is not installed')
    profile = {'toolchain': 'old_agbcc', 'flags': ['-mthumb-interwork', '-O2']}
    source = ('int use(int, int);\nint f(int *p, int n) {\n    int a = p[0];\n    int b = p[1];\n    int i;\n'
              '    for (i = 0; i < n; i++) {\n        a += use(b, i);\n        b ^= p[i];\n    }\n    return a + b;\n}\n')
    dumps = fence_plans.Dumps(profile, '', 'f', tmp_path)
    lreg, greg, code = dumps.of(source)
    assert 'f' in lreg.split('\n')[0] and 'Function f' in greg and code.startswith('f:')
    config = project.compiler_config(tmp_path, {'compiler': profile})
    fenced = fence_plans.fences(source, 'f')
    assert fenced and all(compiler.compile_source(config, '', child).ok for _, child in fenced[:4])
