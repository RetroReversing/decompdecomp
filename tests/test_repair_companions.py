"""Repairs that only pay off together (app/repair_companions.py), and GNU C kept from IDO (draft_repairs.buildable)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

from decompnet.app import deep_permuter, draft_repairs, prove_chain, repair_companions
from decompnet.app.repair_companions import Group

SCRIPTS = Path(__file__).parent.parent / '.claude' / 'skills' / 'match-function' / 'scripts'
GROUPS = (Group(('drop_copy', 'size_matrix'), ('order',)),)


def generate(source):
    """Two copies to drop, one matrix to size, and an order that is right only when the rest is done."""
    out = [('unrelated', source + ' u')]
    if 'copy' in source:
        out.append(('drop_copy', source.replace('copy', '-', 1)))
    if 'matrix' in source:
        out.append(('size_matrix', source.replace('matrix', '=', 1)))
    if 'order' in source:
        out += [('order', source.replace('order', 'wrong')), ('order', source.replace('order', 'right'))]
    return out


START = 'copy copy matrix order'


def score(sources):
    return [0 if s == '- - = right' else 71 if s == START else 85 for s in sources]


def test_a_group_is_followed_to_its_fixed_point_and_every_step_and_end_is_offered():
    found = repair_companions.closures(START, generate(START), generate, groups=GROUPS)
    assert found == [('drop_copy+drop_copy+size_matrix+order', '- - = right'), ('drop_copy+drop_copy+size_matrix+order', '- - = wrong'),
                     ('drop_copy+drop_copy+size_matrix', '- - = order'), ('drop_copy+drop_copy', '- - matrix order')]
    # (`- copy matrix order` is among the options already judged)
    assert repair_companions.closures(START, generate(START), generate, {'order'}, GROUPS) == []
    assert repair_companions.closures('order', generate('order'), generate, groups=GROUPS) == []
    # a rule that always makes another child ends
    endless = lambda s: [('drop_copy', s + 'x')]  # noqa: E731
    assert len(repair_companions.closures('a', endless('a'), endless, groups=GROUPS)) < repair_companions.LIMIT


def test_a_group_whose_steps_fit_anything_waits_for_the_family_that_tells():
    told = (Group(('drop_copy', 'size_matrix'), ('order',), when=('size_matrix',)),)
    assert repair_companions.closures(START, generate(START), generate, groups=told) \
        == repair_companions.closures(START, generate(START), generate, groups=GROUPS)
    plain = 'copy copy order'  # no matrix: another kind of function
    assert repair_companions.closures(plain, generate(plain), generate, groups=told) == []
    assert repair_companions.closures(plain, None, generate, groups=told) == []
    assert repair_companions.closures(START, None, generate, groups=told)
    # a call that names families without the telling one does not run the group
    assert repair_companions.closures(START, generate(START), generate, {'drop_copy', 'order'}, told) == []


def test_a_function_no_group_fits_is_asked_about_once():
    from decompnet.app import repair_generation
    asked = []

    def counted(source):
        asked.append((source, set(repair_generation.ACTIVE.get().families)))
        return generate(source)
    told = (*GROUPS, Group(('drop_copy',), ('order',), when=('tells',)))
    assert repair_companions.closures('nothing here', None, counted, groups=told) == []
    assert asked == [('nothing here', {'drop_copy', 'size_matrix', 'tells'})]
    # the groups the app has, too: each family on its own made twelve requests for the same source
    asked.clear()
    assert repair_companions.closures('nothing here', None, counted, groups=repair_companions.GROUPS) == [] and len(asked) == 1
    # what is found is the same as from children made before
    assert repair_companions.closures(START, None, counted, groups=GROUPS)[0] == ('drop_copy+drop_copy+size_matrix+order', '- - = right')


def test_a_chain_takes_what_only_helps_together(monkeypatch):
    monkeypatch.setattr(repair_companions.closures, '__defaults__', (None, GROUPS))
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location('prove_chain_script', SCRIPTS / 'prove_chain.py')
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    ends = 'drop_copy+drop_copy+size_matrix+order'
    for near in (True, False):  # near the end before a step's own children; anywhere once a step found nothing
        for module in (repair_companions, script):
            monkeypatch.setattr(module, 'NEAR', 200 if near else 0)
        judged = []
        final, best, taken, _ = prove_chain.chain(START, generate, lambda s, judged=judged: judged.extend(s) or score(s))
        assert (final, best, taken[0][0], len(taken)) == ('- - = right', 0, ends, 1)
        assert len(judged) == (5 if near else 10)
        seen = []
        final, best, steps = script.prove(START, generate, lambda s, seen=seen: seen.append(s) or score([s])[0], None,
                                          log=lambda line: None)
        assert (final, best, steps) == ('- - = right', 0, [(ends, 0)]) and len(seen) == len(judged)


def test_the_deep_permuter_tries_them_on_a_near_miss(monkeypatch):
    monkeypatch.setattr(repair_companions.closures, '__defaults__', (None, GROUPS))
    monkeypatch.setattr(prove_chain, 'generator', lambda net, proj, fn, flags: generate)
    monkeypatch.setattr(deep_permuter, 'compiler_for', lambda *a: {'flags': ['-O2']})
    judged = []
    search = SimpleNamespace(net=SimpleNamespace(cfg=lambda proj: {}), log=lambda line: None, check=lambda: None,
                             _score=lambda agent, proj, fn, child, best, fork: judged.append(child) or score([child])[0],
                             _trial_proposals=lambda agent, proj, fn, candidates, fork: candidates)
    search._first_better = lambda *a: deep_permuter.Search._first_better(search, *a)
    fn = {'name': 'f', 'vram': 0, 'status': 'open', 'best_score': 71, 'best_source': START}
    assert deep_permuter.Search.companions_pass(search, None, {}, fn, 71, None) == 0 and judged == ['- - = right']
    assert deep_permuter.Search.companions_pass(search, None, {}, {**fn, 'best_score': 900}, 900, None) == 900
    assert len(judged) == 1


def test_the_companions_count_against_the_cap(monkeypatch):
    monkeypatch.setattr(repair_companions.closures, '__defaults__', (None, GROUPS))
    judged = []
    _, best, _, notes = prove_chain.chain(START, generate, lambda s: judged.extend(s) or [71 if t == START else 85 for t in s],
                                          max_judged=6)
    assert best == 71 and len(judged) <= 1 + 6 + 4 and notes  # (the start, the cap, one round of the families past it)


def test_a_group_names_rules_once():
    for group in repair_companions.GROUPS:
        names = (*group.steps, *group.last)
        assert len(names) == len(set(names)) and group.last


def test_the_literals_come_with_what_undoes_the_search_around_the_raw_reads():
    """Each step alone is far worse than the saved best, so nothing that wants an improvement takes them."""
    steps = {'raw fenced': [('float_literal_global', 'literals fenced')],
             'literals fenced': [('void_address_fence_strip', 'literals held')],
             'literals held': [('block_float_literal_inline', 'literals')], 'literals': [('fence_strip', 'exact')]}

    def make(source):
        return steps.get(source, [])
    found = repair_companions.closures('raw fenced', make('raw fenced'), make)
    assert ('float_literal_global+void_address_fence_strip+block_float_literal_inline+fence_strip', 'exact') in found
    assert repair_companions.closures('plain', [('fence_strip', 'x')], make) == []


def test_a_double_store_run_gets_its_literals_its_zeros_and_no_wrapper_in_one_child():
    """A camera's set-up, 958 with nothing better one step away: 835 with all four, 0 after two statement swaps."""
    steps = {'raw': [('double_literal_global', 'one literal'), ('zero_word_pair_double_member', 'zeros')],
             'one literal': [('double_literal_global', 'literals')], 'literals': [('zero_word_pair_double_member', 'both')],
             'both': [('one_shot_unwrap', 'unwrapped')]}

    def make(source):
        return steps.get(source, [])
    found = repair_companions.closures('raw', make('raw'), make)
    assert ('double_literal_global+double_literal_global+zero_word_pair_double_member+one_shot_unwrap', 'unwrapped') in found
    # (no word pairs of zeros: not that kind of function)
    assert repair_companions.closures('unwrapped', [('padding_int_params_between_doubles', 'x')], make) == []


def test_gnu_c_is_not_offered_to_ido():
    ido, gcc = ['-O2', '-mips2', '-G', '0', '-non_shared'], ['-O2', '-G0', '-mips3']
    source, texts = 'x = a;', ['x = b;', '__typeof__(a) t = a; x = t;', 'x = ({ a; });']
    assert draft_repairs.buildable(source, texts, ido) == ['x = b;']
    assert draft_repairs.buildable(source, texts, gcc) == texts
    assert draft_repairs.buildable(texts[1], texts, ido) == texts  # (a source that has some already is left alone)


def test_every_statement_move_after_a_const_table_read_is_offered():
    """Two moves for each statement: the one that gains was 28th of 48, and a cap of 24 could cut it."""
    def make(source):
        if source == 'raw':
            return [('const_extern_read_table', 'table')]
        if source == 'table':
            return [('far_statement_moves', f'move {n}') for n in range(48)]
        return []
    found = [child for _, child in repair_companions.closures('raw', make('raw'), make)]
    assert {f'move {n}' for n in range(48)} <= set(found)
