"""A repair that outlasts its deadline costs its own proposals, not everybody's (app/repair_batch.py, repairs/_bounded.py).

One module ran for over eight minutes on a very large function. The draft pass asked for every repair in one library call, so
the proposal worker was stopped with all of them inside, and nothing said which repair it was; a caller that asked for one
repair waited for it however long it took."""
import json
import logging
import threading
import time
from types import SimpleNamespace

import pytest

from decompnet.app import generation_calls, repair_batch, repair_generation, rust_generate
from decompnet.repairs import _bounded, _registry


@pytest.fixture
def slow(monkeypatch):
    """A batch library whose repair `zz_slow` waits until the test ends."""
    release = threading.Event()

    def run_many(requests, threads=1):
        if any(request['module'] == 'zz_slow' for request in requests):
            release.wait(30)
        return [{'children': [{'family': request['module'], 'source': request['module']}]} for request in requests]

    monkeypatch.setattr(repair_batch, 'run_many', run_many)
    monkeypatch.setattr(repair_batch, 'available', lambda: True)
    _bounded.clear()
    yield
    release.set()
    _bounded.clear()


def _repair(module):
    def variants(**_context):
        raise AssertionError('served by the batch')
    return _registry.Repair(module=module, families=(module,), variants=variants, needs=('source', 'name'), order=0,
                            lanes=('draft',), archs=(), rule=True)


def test_a_batch_at_its_deadline_keeps_the_answers_made_and_names_the_repair_still_running(slow, caplog):
    repairs = [_repair(name) for name in ('aa_first', 'zz_slow', 'bb_third')]
    context = {'source': 'int f(void) { return 0; }', 'name': 'f'}
    caplog.set_level(logging.WARNING)
    with repair_generation.session(SimpleNamespace(), ('test',), time.monotonic() + 1,
                                   {'aa_first', 'zz_slow', 'bb_third'}) as state:
        served = repair_batch.serve(repairs, context)
        time.sleep(.1)  # past the deadline: what the library already answered still counts
        found = {module: repair_generation.call(stage, **context) for module, stage in served.items()}
    assert found == {'aa_first': [('aa_first', 'aa_first')], 'zz_slow': [], 'bb_third': [('bb_third', 'bb_third')]}
    assert state.incomplete and _bounded.ABANDONED.is_set()
    assert 'still running: zz_slow' in caplog.text


def test_a_batch_that_ends_in_time_answers_everything_in_order(slow):
    requests = [{'module': f'm{at}', 'context': {'source': 'x' * 200_000}} for at in range(30)]
    answers, unfinished, running = repair_batch.run_within(requests, 30)
    assert [answer['children'][0]['source'] for answer in answers] == [f'm{at}' for at in range(30)]
    assert not unfinished and not running and not _bounded.ABANDONED.is_set()


def test_one_repair_asked_for_directly_has_a_bound(monkeypatch, caplog):
    release = threading.Event()
    monkeypatch.setattr(_registry._library, 'load', lambda: SimpleNamespace(
        request=lambda _symbol, _body: release.wait(30) and None))
    monkeypatch.setattr(_bounded, 'SECONDS', .2)
    caplog.set_level(logging.WARNING)
    started = time.monotonic()
    try:
        assert _registry.run_json('zz_slow', {'name': 'f', 'source': ''}) == []
    finally:
        release.set()
        _bounded.clear()
    assert time.monotonic() - started < 10 and 'zz_slow was still running on f' in caplog.text


def test_library_calls_past_the_deadline_are_not_started(monkeypatch):
    ran = []
    monkeypatch.setattr(generation_calls, '_target', lambda name: ('builtins', 'list'))
    real = generation_calls.serve

    def one(name, args, kwargs, ask):
        if name == 'batch':
            return real(name, args, kwargs, ask)
        ran.append(name)
        _bounded.BY.set(time.monotonic() - 1)
        return ['made']
    monkeypatch.setattr(generation_calls, 'serve', one)
    token = _bounded.BY.set(time.monotonic() + 30)
    try:
        assert real('batch', [['a', []], ['b', []]], {}, None) == [['made'], []]
    finally:
        _bounded.BY.reset(token)
        _bounded.clear()
    assert ran == ['a']


def test_the_lane_process_is_told_how_long_it_has(monkeypatch):
    sent = []
    server = SimpleNamespace(generate=lambda payload, check, timeout: sent.append(payload) or
                             {'results': [{'value': []}], 'late': ['zz_slow'], 'unanswered': 1})
    monkeypatch.setattr(rust_generate, '_library', lambda: 'lib')
    monkeypatch.setattr('decompnet.app.rust_permuter.generate_server', lambda: server)
    with rust_generate._until({'_by': time.monotonic() + 100, '_generation': {'deadline': time.monotonic() + 10}}):
        assert rust_generate._ask({0: {'kind': 'run', 'module': 'zz_slow', 'context': {}}}, None) == {0: []}
    assert 5 < sent[0]['seconds'] <= 7
    assert rust_generate._seconds(None) == rust_generate.TIMEOUT * .9
    json.dumps(sent[0])
