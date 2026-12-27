"""What the user set aside as library code, carried to the same function in their other games (app/library_twins.py)."""
import json
from types import SimpleNamespace

import pytest

from decompnet.app.twins import Job, Print
from tests.test_similar_matches import pair as pair_fixture

pair = pytest.fixture(pair_fixture.__wrapped__)


@pytest.fixture
def games(pair, monkeypatch):
    """Two games with the same 32-byte function, open in both."""
    with pair.store.tx() as db:
        db.execute("UPDATE functions SET name='f', status='open', matched_source=NULL, "
                   "target=(SELECT target FROM functions WHERE id=1)")
    monkeypatch.setattr(pair.twins, '_attempt_twin', lambda *a, **k: ('miss', 'score 20'))
    return SimpleNamespace(net=pair, slug='source', name='f')


def carried(games):
    games.net.twins.across_games('destination', Job())
    return games.net._function(games.name, 'destination')


def test_a_library_decision_reaches_the_same_code_in_another_game(games):
    games.net.set_aside_by_you(games.name, games.slug, 'm4a MPlayMain', library=True)
    fn = carried(games)
    meta = json.loads(fn['meta'])
    assert fn['status'] == 'asm'
    assert meta['asm_code'].startswith('library code, identical to') and 'm4a MPlayMain' in meta['asm_code']
    assert 'verified_assembly' not in meta  # the user's word, not a proof
    # carried decisions aren't decisions: it doesn't come back to the game it was taken back in
    games.net.reopen(games.name, games.slug)
    games.net.twins.across_games(games.slug, Job())
    assert games.net._function(games.name, games.slug)['status'] == 'open'


def test_a_function_given_back_stays_with_the_agents(games):
    games.net.set_aside_by_you(games.name, games.slug, 'm4a', library=True)
    assert carried(games)['status'] == 'asm'
    games.net.reopen(games.name, 'destination')
    assert carried(games)['status'] == 'open'


def test_no_c_makes_it_is_about_that_game_alone(games):
    games.net.set_aside_by_you(games.name, games.slug, 'a piece of another function')
    assert carried(games)['status'] == 'open'


def test_a_claimed_function_and_a_project_that_matches_library_code_are_left(games):
    from decompnet.app import sdk_assembly

    games.net.set_aside_by_you(games.name, games.slug, 'm4a', library=True)
    sdk_assembly.choose_c(games.net, 'destination', False)
    assert carried(games)['status'] == 'open'
    sdk_assembly.choose_c(games.net, 'destination', True)
    agent, _ = games.net.local_agent('claude-opus-5.5-1')
    games.net.claim_row(agent, 'destination', games.name)
    assert carried(games)['status'] == 'open'


def test_code_that_matched_here_is_this_games_own(games):
    games.net.set_aside_by_you(games.name, games.slug, 'm4a', library=True)
    fn = games.net._function(games.name, 'destination')
    with games.net.store.tx() as db:
        db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,relocs,unit,vram,rom_offset,status) "
                   "SELECT project_id,'same_code',size,n_insns,target,relocs,unit,vram+0x100,rom_offset,'matched' "
                   "FROM functions WHERE id=?", (fn['id'],))
    assert carried(games)['status'] == 'open'


def test_imported_projects_compare_their_objects(games, monkeypatch):
    from decompnet.app import library_twins

    net = games.net
    net.set_aside_by_you(games.name, games.slug, 'dolphin SDK', library=True)
    a, b = net._function(games.name, games.slug), net._function(games.name, 'destination')
    same = Print('object-key', [], 64)
    monkeypatch.setattr(net, 'fork_slug', lambda slug: slug)
    monkeypatch.setattr(net.twins, '_fork_prints', lambda proj, **_: {a['id']: same})
    monkeypatch.setattr(net.twins, 'prints', lambda proj: {b['id']: same})
    assert library_twins.carry(net.twins, net._project('destination'), [net._project(games.slug)]) == 1
    assert net._function(games.name, 'destination')['status'] == 'asm'


def test_a_written_address_reaches_the_other_game_changed(pair, monkeypatch):
    """The exact cross-game transfer: identical code whose C names a global by its number."""
    with pair.store.tx() as db:
        for fid, address in ((1, 0x80100010), (2, 0x80200010)):
            db.execute("UPDATE functions SET target=(SELECT target FROM functions WHERE id=1), relocs=? WHERE id=?",
                       (json.dumps([[8, 5, address], [12, 6, address]]), fid))
        db.execute("UPDATE functions SET matched_source='void old(void) { *(int *)0x80100010 = 0; }' WHERE id=1")
    seen = []
    monkeypatch.setattr(pair.twins, '_attempt_twin',
                        lambda agent, proj, a, b, source, *rest, **kwargs: seen.append(source) or ('miss', 'score 20'))
    pair.twins.across_games('destination', Job())
    assert seen and 'void new(void) { *(int *)0x80200010 = 0; }' in seen[0]
