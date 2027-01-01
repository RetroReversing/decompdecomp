"""A library repair that ends its process (an abort, a stack overflow) ends a proposal worker, never the app, and costs
that one repair on that one function. The dying worker is simulated: no compiler, game or crashing library needed."""
import base64
import json
import pickle

import pytest

from decompnet.app import (
    deep_proposals,
    draft_repairs,
    library_registry,
    offload,
    proposal_crashes,
    repair_batch,
    repair_generation,
)
from decompnet.repairs import _registry


class _Repair:
    def __init__(self, module, family):
        self.module, self.families, self.rule = module, (family,), False

    def function(self):
        def variants(source, name):
            return [(self.families[0], f'{source} /* {self.module} */')]
        variants.__module__ = f'decompnet.repairs.{self.module}'
        return variants

    def arguments(self, context):
        return {'source': context['source'], 'name': context['name']}


@pytest.fixture
def installed():
    offload.install()
    yield
    offload.uninstall()


def test_the_calls_that_take_a_draft_to_the_library_run_in_a_worker(installed):
    from decompnet.app import fence_plans
    assert library_registry.run_declared.__offloaded__
    assert library_registry.run_rule.__offloaded__
    assert fence_plans.rust_answer.__offloaded__


def test_a_record_rewrite_that_ends_its_worker_leaves_the_others_their_children(installed, monkeypatch):
    from decompnet.app import profile_drafts, repair_asm
    repairs = [_Repair('first', 'typed_draft'), _Repair('dies', 'typed_draft'), _Repair('last', 'typed_record_loops')]
    monkeypatch.setattr(library_registry, 'everything', lambda: repairs)
    monkeypatch.setattr(repair_asm, 'current', lambda *_args: '')

    def worker(request, check, handlers=None):
        qual, args, kwargs = pickle.loads(base64.b64decode(request[1:]))
        if args[0] == 'dies':
            return {'candidates': [], 'incomplete': True}  # what proposal_crashes gives up with
        with monkeypatch.context() as child:
            child.setattr(offload, 'IN_WORKER', True)  # this stands for the worker: the stub runs the function there
            return b'P' + base64.b64encode(offload.serve(base64.b64encode(pickle.dumps((qual, args, kwargs)))))
    monkeypatch.setattr(draft_repairs, '_worker_batch', worker)

    class Net:
        def _context(self, *_args):
            return None

    fn = {'name': 'func', 'vram': 0, 'asm': '', 'unit': 'u'}
    children = profile_drafts.record_children(Net(), {'id': 1, 'arch': 'mips'}, fn, 'C')
    assert [(family, text.split('/* ')[1]) for family, text in children] == [('typed_draft', 'first */'),
                                                                          ('typed_record_loops', 'last */')]


def test_a_batch_that_ends_its_worker_is_blamed_down_to_the_one_repair(monkeypatch):
    """The draft pass asks the library for all its repairs in one call on several threads, which names none of them."""
    repairs = [_Repair('first', 'a'), _Repair('dies', 'b'), _Repair('last', 'c')]
    marks = []
    monkeypatch.setattr(repair_generation, '_mark', lambda stages: marks.append(stages[-1] if stages else ''))
    monkeypatch.setattr(repair_batch, 'available', lambda: True)
    monkeypatch.setattr(proposal_crashes, 'KNOWN', {})

    class Died(Exception):
        pass

    died_in = []

    def run_many(requests, threads):
        if any(request['module'] == 'dies' for request in requests):
            died_in.append(marks[-1])  # what the dead worker's stage file holds: no `finally` runs there
            raise Died
        return [{'children': [{'family': 'f', 'source': request['module']}]} for request in requests]

    def run_within(requests, seconds, threads=repair_batch.THREADS, stages=None):
        if stages is None:
            run_many(requests, threads)
        answers = []
        for request, stage in zip(requests, stages):
            repair_generation._mark([stage])
            answers += run_many([request], 1)
        return answers, set(), []
    monkeypatch.setattr(repair_batch, 'run_within', run_within)

    crashes = proposal_crashes.Crashes(b'[["C","func"],{}]')
    served = None
    for _worker in range(proposal_crashes.LIMIT):
        token = repair_generation.SKIP_STAGES.set(frozenset(crashes.skip))
        try:
            served = repair_batch.serve(repairs, {'source': 'C', 'name': 'func'})
            break
        except Died:
            error = deep_proposals.WorkerStopped('stopped')
            error.stage = died_in[-1]
            assert crashes.crashed(error)
        finally:
            repair_generation.SKIP_STAGES.reset(token)
    assert crashes.lost == 2 * proposal_crashes.BLAMES
    assert crashes.skip == {repair_batch.BATCH_STAGE, 'decompnet.repairs.dies.' + _Repair('dies', 'b').function().__qualname__}
    assert {module: stage.children for module, stage in served.items()} == {'first': [('f', 'first')], 'last': [('f', 'last')]}


def test_the_batch_one_at_a_time_names_each_repair_as_it_runs(monkeypatch):
    marks, sizes = [], []
    monkeypatch.setattr(repair_generation, '_mark', lambda stages: marks.append(stages[-1] if stages else ''))
    monkeypatch.setattr(repair_batch, 'run_many', lambda requests, threads: sizes.append(len(requests)) or [1] * len(requests))
    requests = [{'module': name, 'context': {'source': 'C' * repair_batch.CHUNK_CHARS * 3}} for name in 'ab']
    answers, unfinished, _running = repair_batch.run_within(requests, 10, stages=['one', 'two'])
    assert (answers, unfinished, sizes) == ([1, 1], set(), [1, 1])
    assert marks == ['one', '', 'two', '']


def test_a_call_of_the_local_lane_that_crashed_is_left_out_and_the_others_answer(monkeypatch):
    from decompnet.app import generation_calls
    repairs = [_Repair('dies', 'b'), _Repair('last', 'c')]
    monkeypatch.setattr(library_registry, 'everything', lambda: repairs)
    monkeypatch.setattr(library_registry, 'run_rule', lambda module, **_context: [('f', module)])
    monkeypatch.setitem(generation_calls.CALLS, library_registry.RULE_CALL, ('decompnet.app.library_registry', 'run_rule'))
    stage = repair_generation.stage(repairs[0].function())
    token = repair_generation.SKIP_STAGES.set(frozenset({stage}))
    try:
        calls = [[library_registry.RULE_CALL, [repair.module], {}] for repair in repairs]
        assert generation_calls.serve('batch', calls, {}, None) == [[], [['f', 'last']]]
    finally:
        repair_generation.SKIP_STAGES.reset(token)


def test_a_repair_s_error_crosses_the_worker_s_pipe():
    error = pickle.loads(pickle.dumps(_registry.RunError('a', 'missing', 'gone')))
    assert (error.module, error.kind, str(error)) == ('a', 'missing', 'a: gone (missing)')


def test_what_crashed_on_a_function_is_not_asked_of_the_shared_lane_process(monkeypatch):
    """A crash there ends every search in it. The draft pass and the local lane both remember by function."""
    from decompnet.app import rust_generate
    repairs = [_Repair('dies', 'b'), _Repair('last', 'c')]
    monkeypatch.setattr(library_registry, 'everything', lambda: repairs)
    monkeypatch.setattr(library_registry, 'runnable', lambda *_args, **_kwargs: repairs)
    monkeypatch.setattr(rust_generate, 'resolve', lambda name, args, kwargs: {'kind': 'run', 'module': args[0]})
    monkeypatch.setenv('DECOMP_RUST_TWINS', '0')
    monkeypatch.setattr(proposal_crashes, 'KNOWN',
                        {'func': {repair_generation.stage(repairs[0].function())}})
    draft = json.dumps([['int func(void) { return 0; }', 'func', 'mips'], {}]).encode()
    assert [call['module'] for call in rust_generate.plan_draft(draft)[2].values()] == ['last']
    local = [['decomprepair.registry.run', [repair.module], {'source': 'C', 'name': 'func'}] for repair in repairs]
    batch = json.dumps([local, {'_call': 'batch'}]).encode()
    assert [call['module'] for call in rust_generate.plan(batch)[3].values()] == ['last']
    assert proposal_crashes.Crashes(batch).skip == proposal_crashes.KNOWN['func']  # the worker leaves it out too


def test_a_fence_plan_that_ends_its_worker_is_no_plan(monkeypatch):
    from decompnet.app import fence_plans
    from decompnet.network import NetworkError

    def gone(*_args):
        raise NetworkError('kept stopping its proposal worker')
    monkeypatch.setattr(fence_plans, 'rust_answer', gone)
    assert fence_plans.library('sites', 'C', 'f') is None
