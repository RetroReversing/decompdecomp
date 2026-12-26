"""The autopilot's short run of the repair library over a saved C it has not seen (app/library_round.py)."""
import threading
from types import SimpleNamespace

import pytest

from decompnet.app import agent_tokens, deep_permuter, library_round, prove_chain, store_order_climb

FN = {'id': 1, 'name': 'f', 'vram': 0x80000000, 'status': 'open', 'best_score': 560, 'best_source': 'start', 'n_insns': 75}
PROJ = {'id': 1, 'slug': 'game', 'arch': 'mips'}


@pytest.fixture
def net(monkeypatch):
    rows, judged = {}, []
    monkeypatch.setattr(agent_tokens, 'target_scope', lambda net, fn, extra: '')
    monkeypatch.setattr(store_order_climb, '_read', lambda net, proj, fn, signature: rows.get(signature))
    monkeypatch.setattr(store_order_climb, '_write', lambda net, proj, fn, signature, outcome, record, reason: rows.update({signature: record}))
    monkeypatch.setattr(library_round, 'compiler_for', lambda *a: {'flags': '-O2'})
    monkeypatch.setattr(prove_chain, 'generator', lambda net, proj, fn, flags: lambda source: (
        [('far', 'worse'), ('parameter_copy_drop', 'closer')] if source == 'start' else [('second', 'exact'), ('far', 'last')]))

    class Search:
        def __init__(self, net, minutes, limit, log, fn):
            self.log, self.tested, self.limit = log, 0, limit

        def check(self):
            self.log.check_cancel()

        def _score(self, agent, proj, fn, text, best, fork):
            self.tested += 1
            judged.append(text)
            return {'worse': 900, 'closer': 40, 'exact': 0}[text]
    monkeypatch.setattr(deep_permuter, 'Search', Search)
    return SimpleNamespace(is_rom=lambda proj: True, links={}, cfg=lambda proj: {}, autopilots={}, rows=rows, judged=judged)


def test_a_new_best_gets_a_short_run_of_the_library_once(net):
    assert library_round.run(net, None, PROJ, FN)
    assert net.judged == ['worse', 'closer', 'exact']  # (nothing after an exact one)
    assert {r['score'] for r in net.rows.values()} == {0} and list(net.rows.values())[0]['steps'] == ['parameter_copy_drop', 'second']
    assert not library_round.run(net, None, PROJ, FN) and len(net.judged) == 3  # the same C and build: once
    assert not library_round.run(net, None, PROJ, {**FN, 'best_source': 'exact'}) and len(net.judged) == 3  # nor its own result
    library_round.run(net, None, PROJ, {**FN, 'best_source': 'closer', 'best_score': 40})  # another best: again
    assert len(net.judged) == 4


@pytest.mark.parametrize('change', [{'status': 'matched'}, {'best_source': None}, {'best_score': 0}, {'best_score': None},
                                    {'best_score': library_round.CLOSE + 1}, {'n_insns': library_round.SIZE + 1}])
def test_only_an_open_small_near_miss_is_run(net, change):
    assert not library_round.run(net, None, PROJ, {**FN, **change}) and not net.judged and not net.rows


def test_projects_judged_elsewhere_are_left_alone(net):
    net.links = {'game': object()}
    assert not library_round.run(net, None, PROJ, FN)
    net.links, net.is_rom = {}, lambda proj: False
    assert not library_round.run(net, None, PROJ, FN) and not net.judged


def test_stop_ends_it_and_leaves_it_to_be_run_again(net):
    stop = threading.Event()
    stop.set()
    net.autopilots = {'game': {'stop': stop}}
    with pytest.raises(deep_permuter.SearchLimit):
        library_round.run(net, None, PROJ, FN)
    assert not net.judged and not net.rows
