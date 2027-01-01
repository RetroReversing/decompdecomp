"""The library's refused call-argument children: judged for exactness only, and otherwise as if never made."""
from types import SimpleNamespace as NS

import pytest

from decompnet import scoring
from decompnet.app import refused_calls
from decompnet.app.engine import RomNetwork, autopilot
from decompnet.repairs import _registry

from .test_autopilot_critical_path import tiny_game

BEST = 'int f(void){return g(1, 2);}'
CHILD = 'int f(void){return g(1);}'


@pytest.fixture
def setup(tmp_path, monkeypatch):
    net = RomNetwork(tmp_path / 'app.db', tmp_path)
    proj = tiny_game(net)
    fid = net.store.one('SELECT id FROM functions')['id']
    with net.store.tx() as db:
        db.execute('UPDATE functions SET best_source=?, best_score=200 WHERE id=?', (BEST, fid))
    agent, _ = net.local_agent('autopilot')
    asked = []

    def run_json(module, context):
        asked.append((module, context['source']))
        return [('call_arity', CHILD)]
    monkeypatch.setattr(_registry, 'run_json', run_json)
    monkeypatch.setattr(net, '_asm_text', lambda *a: 'jal g\nnop\n')   # (the game has no files)
    monkeypatch.setattr(net, '_compile', lambda *a: NS(ok=True, obj=b'object'))
    monkeypatch.setattr(net, '_evaluate', lambda *a: (NS(code=b'code', relocs=[]), None, []))
    monkeypatch.setattr(net, '_target_obj', lambda *a: object())
    row = lambda: net.store.one('SELECT * FROM functions WHERE id=?', fid)
    return net, proj, agent, row, asked


def verdict(monkeypatch, score):
    monkeypatch.setattr(autopilot.scoring, 'diff', lambda *a: scoring.DiffResult(score, 1000, [], score == 0))


def everything(net):
    return {table: [dict(row) for row in net.store.all(f'SELECT * FROM {table}')]
            for table in ('functions', 'attempts', 'repair_attempt_provenance', 'claims')}


def test_a_child_that_scores_better_but_is_not_exact_leaves_everything_as_it_was(setup, monkeypatch):
    net, proj, agent, row, asked = setup
    verdict(monkeypatch, 100)   # (closer than the saved best, which is what made such a child dangerous)
    before = everything(net)
    assert not refused_calls.run(net, agent, proj, row())
    assert everything(net) == before
    assert not refused_calls.run(net, agent, proj, row()) and len(asked) == 1   # asked once per source


def test_an_exact_child_is_saved_as_the_match(setup, monkeypatch):
    net, proj, agent, row, asked = setup
    verdict(monkeypatch, 0)
    assert refused_calls.run(net, agent, proj, row())
    assert row()['status'] == 'matched' and 'g(1);' in net._source_of(row())
    assert asked == [(refused_calls.NAME, BEST)]


def test_a_far_draft_and_a_library_without_the_answer_compile_nothing(setup, monkeypatch):
    net, proj, agent, row, asked = setup
    compiled = []
    monkeypatch.setattr(net, '_compile', lambda *a: compiled.append(a))
    far = dict(row(), best_score=refused_calls.NEAR + 1)
    assert not refused_calls.run(net, agent, proj, far) and not asked

    def unknown(module, context):
        raise _registry.RunError(module, 'unknown', f'{module} is not a declared repair')
    monkeypatch.setattr(_registry, 'run_json', unknown)
    assert not refused_calls.run(net, agent, proj, row()) and not compiled


def test_a_search_that_records_nothing_gets_only_an_exact_child(setup):
    net, proj, _, row, asked = setup
    before = everything(net)
    judged = []

    def scores(value):
        return lambda sources: judged.extend(sources) or [value] * len(sources)
    assert refused_calls.exact(net, proj, row(), BEST, scores(100)) is None and judged == [CHILD]
    assert refused_calls.exact(net, proj, row(), BEST, scores(0)) == (CHILD, 0, [(refused_calls.FAMILY, 0, 1, 1)], [])
    assert asked == [(refused_calls.NAME, BEST)] * 2 and everything(net) == before


def test_the_saved_source_pass_ends_with_it(setup, monkeypatch):
    net, proj, agent, row, _ = setup
    verdict(monkeypatch, 0)
    for step in ('return_repair_autopilot', 'twin_fit_autopilot', 'profile_probe_autopilot', 'store_order_autopilot',
                 'library_round'):
        monkeypatch.setattr(f'decompnet.app.{step}.run', lambda *a: False)
    assert net._autopilot_repair_one(agent, proj, row()['id']) == 'match'
