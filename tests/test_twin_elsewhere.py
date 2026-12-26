"""Look-alikes from the user's other games (app/twin_elsewhere.py) and the one index of them (app/donor_library.py)."""
import json
from types import SimpleNamespace

import pytest

from decompnet import toolchains
from decompnet.app import donor_library, lookalike_profiles, mcp_gateway, twin_elsewhere
from tests.test_similar_matches import pair as pair_fixture
from tests.test_similarity_rust import _gateway_exe

pair = pytest.fixture(pair_fixture.__wrapped__)


@pytest.fixture
def rust(monkeypatch):
    exe = _gateway_exe() or mcp_gateway.built()
    if exe is None:
        pytest.skip('needs the Rust worker')
    monkeypatch.setattr(mcp_gateway, 'program', lambda: exe)
    monkeypatch.setenv('DECOMP_RUST_SIMILARITY', 'on')


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(donor_library, '_LIBRARIES', {})
    monkeypatch.setattr(twin_elsewhere, '_FILLED', {})


def words(*values):
    return b''.join(v.to_bytes(4, 'big') for v in values)


def body(n):
    """Twelve instructions no other `n` has in this order."""
    return words(*[(0x24020000, 0x8c820000, 0x00451021, 0xac820000, 0x00021080)[(n >> k) % 5] | (k if (n >> k) % 5 in (0, 1, 3) else 0)
                   for k in range(10)], 0x03e00008, 0)


def test_the_index_holds_every_donor_and_later_adds_only_new_ones(rust, monkeypatch):
    monkeypatch.setattr(donor_library, 'BATCH', 3)
    code, asked = {n: body(n * 37) for n in range(1, 11)}, []

    def rows(net, pid, sql, ids):
        asked.append(json.loads(ids))
        return [{'id': i, 'target': code[i]} for i in json.loads(ids)]
    monkeypatch.setattr(donor_library, '_rows', rows)
    library = donor_library.Library(True)
    index = library.fill(None, [(1, n, 'a') for n in range(1, 9)])
    assert set(library.have) == set(range(1, 9)) and [len(a) for a in asked] == [3, 3, 2]
    assert index.query_mips_scores(code[1], True, 1)[0][1] == 1.0  # (the first read is still there)
    assert library.fill(None, [(1, n, 'a') for n in range(1, 11)]) is index and asked[3:] == [[9, 10]]
    library.fill(None, [(1, 9, 'split again')])
    assert set(library.have) == {9}


def test_a_matched_function_of_another_game_is_found_and_one_no_longer_matched_is_not(rust, pair):
    pair.twins.index_project(pair._project('source'))
    proj, fn = pair._project('destination'), pair._function('new', 'destination')
    [(donor, score)] = twin_elsewhere.closest(pair, proj, fn, 2)
    assert donor['name'] == 'old' and donor['project']['slug'] == 'source' and score >= twin_elsewhere.FLOOR
    _, _, sources, _ = twin_elsewhere.look_alike(pair, proj, fn, '', donor, score)
    assert any('new(int' in s for s in sources)
    with pair.store.tx() as db:
        db.execute("UPDATE functions SET status='open' WHERE id=1")
    assert twin_elsewhere.closest(pair, proj, fn, 2) == []


def test_without_the_rust_worker_or_for_another_processor_there_are_none(pair, monkeypatch):
    proj, fn = pair._project('destination'), pair._function('new', 'destination')
    monkeypatch.setattr(donor_library, 'available', lambda: False)
    assert twin_elsewhere.closest(pair, proj, fn, 2) == []
    assert twin_elsewhere.closest(pair, {**dict(proj), 'arch': 'ppc'}, fn, 2) == []


def test_the_donor_s_settings_are_taken_only_when_clearly_closer(monkeypatch):
    scores = {}
    monkeypatch.setattr(lookalike_profiles, 'measure', lambda net, proj, fn, source, settings: scores.get(settings and settings['toolchain']))
    other = {'toolchain': 'other', 'flags': []}

    def chosen(own, theirs, weight=twin_elsewhere.OTHER):
        scores.update({None: own and SimpleNamespace(score=own, exact=False), 'other': SimpleNamespace(score=theirs, exact=not theirs)})
        return twin_elsewhere.closest_settings(None, None, {'name': 'f'}, ['void f(void) {}'], [(None, 1), (other, weight)])
    assert chosen(450, 440) is None and chosen(750, 351) == other and chosen(5, 0) == other
    assert chosen(450, 440, 1) == other  # (its neighbours' settings)
    assert chosen(None, 900) == other  # (it doesn't compile under its own)


def test_only_settings_the_project_may_use_and_has_are_offered(monkeypatch):
    own, donor, around = ({'toolchain': t, 'flags': ['-O2']} for t in ('own', 'donor', 'around'))
    monkeypatch.setattr(twin_elsewhere, '_settings', lambda net, proj, fn: donor if fn['name'] == 'g' else own)
    monkeypatch.setattr(twin_elsewhere, 'neighbours_settings', lambda *a: around)
    monkeypatch.setattr(toolchains, 'installed', lambda t: True)
    allowed = ['own', 'around', 'donor']
    net = SimpleNamespace(cfg=lambda p: {}, console=lambda p: SimpleNamespace(compilers_for=lambda cfg: [SimpleNamespace(id=t) for t in allowed]))
    offered = lambda: twin_elsewhere.options(net, {}, {'name': 'f'}, {'name': 'g', 'project': {}})  # noqa: E731
    assert offered() == [(None, 1), (around, 1), (donor, twin_elsewhere.OTHER)]
    allowed.remove('donor')
    assert offered() == [(None, 1), (around, 1)]
    monkeypatch.setattr(toolchains, 'installed', lambda t: t != 'around')
    assert offered() == [(None, 1)]
