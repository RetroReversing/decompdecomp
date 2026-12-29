"""A helper is told when a function identical to the one it holds is matched (app/twins.py)."""
from types import SimpleNamespace

from decompnet.app.twins import Twins
from decompnet.read_cache import ReadPending


def held(twin_of):
    store = SimpleNamespace(one=lambda *a: {'name': 'other'})
    twins = SimpleNamespace(twin_of=twin_of, net=SimpleNamespace(project_store=lambda pid: store))
    return Twins.matched_while_held(twins, {'id': 1}, {'id': 2})


def test_the_matched_twin_is_named():
    assert 'Matched meanwhile: other is this function' in held(lambda proj, fid: 7)


def test_nothing_without_one_or_while_the_prints_are_made():
    assert held(lambda proj, fid: None) == ''

    def pending(proj, fid):
        raise ReadPending('building')
    assert held(pending) == ''
