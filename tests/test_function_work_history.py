"""Diagnostic measurements affect the hand-off clock, never saved results or chart credit."""
import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from decompnet.app import compiler_experiments, compiler_trial_storage, function_work_history
from decompnet.app.engine.compilers import CompilerMixin
from decompnet.app.forkengine import ForkEngine
from tests.test_claims import _game
from tests.test_match_skill_clock import load
from tests.test_project_storage import scoped  # noqa: F401

START = 1_000_000.0


def saved_trial(net, fn, agent, key, at, result):
    compiler_experiments.save_trial(net, fn, key, {
        'agent': agent.id, 'slug': 'game', 'function': fn['name'],
        'source': 'private source must not leave this endpoint', 'header': 'private header',
        'project_config': {'private': True}, 'compiler': 'test-compiler', 'flags': '-O2', 'result': result})
    store = net.project_store(fn['project_id'])
    selected = store if compiler_trial_storage.legacy_table(store) else compiler_trial_storage.sidecar(store)
    with selected.tx() as db:
        db.execute('UPDATE compiler_trial_evidence SET created_at=? WHERE id=?', (at, key))


@pytest.mark.parametrize('mode', ['rom', 'fork'])
def test_trial_only_progress_is_owned_timed_and_does_not_change_saved_results(tmp_path, monkeypatch, mode):
    net, _ = _game(tmp_path, [('f', 10, 'open')])
    me, _ = net.local_agent('me')
    other, _ = net.local_agent('other')
    with net.store.tx() as db:
        db.execute('UPDATE projects SET config=?', (json.dumps({'kind': mode}),))
        db.execute('UPDATE functions SET best_score=100,best_source=?', ('saved source',))
        db.execute('INSERT INTO attempts(function_id,agent_id,score,created_at) VALUES(1,?,100,?)',
                   (other.id, START - 60))
    fn = net._function('f', 'game')
    saved_trial(net, fn, me, 'improved', START + 50 * 60, {'score': 18, 'exact': False})
    # Retrieving/caching the same diagnostic cannot change its owner or original completion time.
    monkeypatch.setattr(compiler_experiments.time, 'time', lambda: START + 69 * 60)
    compiler_experiments.save_trial(net, fn, 'improved', {'agent': other.id, 'result': {'score': 1, 'exact': False}})
    for name in ('function_detail', '_seed_for', 'try_compiler', '_compile'):
        monkeypatch.setattr(net, name, lambda *a, **k: pytest.fail('metadata read tried to prepare or compile'))
    data = function_work_history.read(net, 'game', 'f', START)
    assert data['complete'] and data['scores'][-1]['agent'] == 'me'
    assert data['scores'][-1]['t'] == START + 50 * 60
    assert 'private' not in json.dumps(data)
    result = load().clock(data['scores'], 'me', START, now=START + 70 * 60)
    assert result['best'] == 18 and result['since_improvement_min'] == 20
    assert result['verdict'] == 'keep going'
    assert result['own_attempts'] == 0 and result['own_diagnostics'] == result['own_measurements'] == 1
    assert net._function('f', 'game')['best_score'] == 100
    assert net._function('f', 'game')['status'] == 'open'
    assert net.store.one('SELECT COUNT(*) n FROM attempts')['n'] == 1


@pytest.mark.parametrize('result', ['score 1 in legacy prose', {'score': 1, 'exact': False, 'pending': True}, {}])
def test_unsupported_diagnostics_only_make_their_session_incomplete(tmp_path, result):
    net, _ = _game(tmp_path, [('f', 10, 'open')])
    agent, _ = net.local_agent('me')
    fn = net._function('f', 'game')
    saved_trial(net, fn, agent, 'old', START - 60, result)
    assert function_work_history.read(net, 'game', 'f', START)['complete']
    saved_trial(net, fn, agent, 'current', START + 60, result)
    data = function_work_history.read(net, 'game', 'f', START)
    assert not data['complete'] and 'structured' in data['reasons'][0]


def test_running_diagnostics_and_truncated_attempts_cannot_look_complete(tmp_path, monkeypatch):
    net, _ = _game(tmp_path, [('f', 10, 'open')])
    agent, _ = net.local_agent('me')
    fn = net._function('f', 'game')
    with compiler_experiments.running(net, fn, agent):
        assert 'still running' in function_work_history.read(net, 'game', 'f', START)['reasons'][0]
    assert function_work_history.read(net, 'game', 'f', START)['complete']
    net._compiler_experiments_running = {(fn['project_id'] + 1, fn['id'], agent.id): START}
    assert function_work_history.read(net, 'game', 'f', START)['complete']
    monkeypatch.setattr(function_work_history, 'MAX_EVENTS', 1)
    with net.store.tx() as db:
        for at in (START, START + 1):
            db.execute('INSERT INTO attempts(function_id,agent_id,score,created_at) VALUES(1,?,1,?)', (agent.id, at))
    assert not function_work_history.read(net, 'game', 'f', START)['complete']


def test_nonfinite_session_time_is_rejected_without_reading_a_project():
    net = SimpleNamespace(_function=lambda *a: pytest.fail('invalid time reached project lookup'))
    for value in (None, 'nan', 'inf', '-1'):
        with pytest.raises(ValueError, match='finite'):
            function_work_history.read(net, 'game', 'f', value)


def test_metadata_reads_sidecar_and_legacy_trials_only_from_the_selected_project(scoped):  # noqa: F811
    net, stores = scoped
    fn = net._function('same_name', 'first')
    compiler_experiments.save_trial(net, fn, 'sidecar', {
        'agent': 1, 'result': {'score': 18, 'exact': False}, 'source': 'private sidecar source'})
    with stores[1].tx() as db:
        compiler_trial_storage.install_table(db, legacy=True)
        db.execute('INSERT INTO compiler_trial_evidence VALUES(?,1,10,1,?,?)',
                   ('legacy', json.dumps({'result': {'score': 20, 'exact': False}}), START + 1))
    before = stores[1].one('SELECT best_score,status FROM functions WHERE id=10')
    got = function_work_history.read(net, 'first', 'same_name', START)
    assert got['complete'] and {r['id'] for r in got['scores']} == {'sidecar', 'legacy'}
    assert {r['agent'] for r in got['scores']} == {'worker'}
    assert not function_work_history.read(net, 'second', 'same_name', START)['scores']
    assert tuple(stores[1].one('SELECT best_score,status FROM functions WHERE id=10')) == tuple(before)


def test_missing_diagnostic_payload_only_blocks_the_applicable_session(tmp_path, monkeypatch):
    net, _ = _game(tmp_path, [('f', 10, 'open')])
    metadata = [{'id': 'missing', 'created_at': START - 1, 'agent_id': 1}]
    def rows(*a, metadata_only=False, **k):
        if metadata_only:
            return metadata
        raise ValueError('saved payload missing')
    monkeypatch.setattr(compiler_trial_storage, 'rows', rows)
    assert function_work_history.read(net, 'game', 'f', START)['complete']
    metadata[0]['created_at'] = START + 1
    assert not function_work_history.read(net, 'game', 'f', START)['complete']


@pytest.mark.parametrize('result', [
    {'score': 18, 'matched': False}, {'score': None, 'held_score': 7, 'matched': False},
    {'score': 0, 'exact': True, 'matched': True}, {'score': None, 'matched': False}])
@pytest.mark.parametrize('compiler', ['current', 'alternate'])
def test_project_diagnostic_returns_raw_structured_measurement_without_parsing_text(monkeypatch, result, compiler):
    restored = []
    console = SimpleNamespace(
        file_compiler=lambda *a: 'own', file_flags=lambda *a: ['-O2'],
        project_compilers=lambda *a: [SimpleNamespace(id='own'), SimpleNamespace(id='alternate')],
        set_file_compiler=lambda fp, source, value: restored.append(value))
    monkeypatch.setattr('decompnet.app.forkengine.consoles.get', lambda *a: console)
    monkeypatch.setattr('decompnet.app.forkengine.profile_attempts.keep', lambda *a: None)
    unit = SimpleNamespace(source='source.c', name='unit')
    fp = SimpleNamespace(unit=lambda *a: unit, source_is_linked=lambda *a: False)
    # A real Path keeps the mock boundary at source reading, never at a compiler command.
    from pathlib import Path
    fp.root = Path('/unused')
    monkeypatch.setattr('decompnet.app.forkengine.source_text.read', lambda *a: 'original')
    engine = SimpleNamespace(
        get=lambda *a: ({'id': 1}, fp, {'platform': 'nds'}),
        _fn=lambda *a: {'name': 'f', 'unit': 'unit', 'status': 'open'},
        net=SimpleNamespace(links=SimpleNamespace(get=lambda *a: None)),
        _hold_for_try=lambda *a: None,
        _build_locks={1: nullcontext()}, _build_unit=lambda *a: restored.append('rebuilt original'),
        _tree=lambda *a: SimpleNamespace(shared=nullcontext, exclusive=nullcontext),
        _unit_lock=lambda *a: nullcontext(), _baseline=lambda *a: None,
        _attempt=lambda *a, **k: result | {'text': 'unparseable display text'})
    got = ForkEngine.try_compiler(engine, None, 'game', 'f', compiler, source='new', keep_match=False, structured=True)
    assert got['score'] == (0 if result.get('exact') else result.get('held_score', result['score']))
    assert got['exact'] == bool(result.get('exact', result['matched']))
    assert restored == (['alternate', 'own', 'rebuilt original'] if compiler == 'alternate' else [])
    legacy = ForkEngine.try_compiler(engine, None, 'game', 'f', compiler, source='new', keep_match=False)
    assert isinstance(legacy, str) and 'unparseable display text' in legacy


def test_shared_engine_forwards_structured_project_request():
    calls = []
    net = SimpleNamespace(fork_slug=lambda _: 'game', forks=SimpleNamespace(
        try_compiler=lambda *a, **k: calls.append(k) or {'score': 18, 'exact': False}))
    assert CompilerMixin.try_compiler(net, None, 'game', 'f', 'current', structured=True)['score'] == 18
    assert calls == [{'keep_match': True, 'structured': True}]
