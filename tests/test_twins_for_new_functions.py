"""A function a split just made is tried against the code already matched here, without waiting for a full pass
(app/twins.py, after_new). All code here is invented."""
import struct
import threading
import time
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from decompnet.app import boundary_repairs, similar_matches, twins
from tests.test_entry_fix_apply import BASE, JR_RA, NOP, calling, project

LEAF = [0x24020001, 0xAC820008, JR_RA, NOP]
LIBRARY = [0x8C820000, 0x24420001, 0xAC820000, 0x8C830004, 0x00431021, JR_RA, NOP]  # no call: nothing to relocate


@pytest.fixture
def game(tmp_path, monkeypatch):
    """'twin' is matched; 'f' holds a leaf and then a copy of it."""
    net, _ = project(tmp_path, monkeypatch, [('twin', LIBRARY, 'matched', []), ('f', LEAF + LIBRARY, 'open', []),
                                             ('other', LIBRARY, 'open', []), ('g', calling(BASE), 'open', [])])

    with net.store.tx() as db:  # the listing a split reads
        for row in net.store.all('SELECT id,vram,rom_offset,target FROM functions'):
            words = struct.unpack(f'>{len(row["target"]) // 4}I', row['target'])
            db.execute('UPDATE functions SET asm=? WHERE id=?', ('\n'.join(
                f'/* {row["rom_offset"] + 4 * i:X} {row["vram"] + 4 * i:08X} {word:08X} */ nop'
                for i, word in enumerate(words)), row['id']))

    class InlineThread:  # only the twins' own worker, and only its own clock
        def __init__(self, *, target, **kwargs):self.target = target
        def start(self):self.target()
    monkeypatch.setattr(twins, 'threading', SimpleNamespace(**{**vars(threading), 'Thread': InlineThread}))
    monkeypatch.setattr(twins, 'time', SimpleNamespace(**{**vars(time), 'sleep': lambda s: None}))
    monkeypatch.setattr('decompnet.app.workers.lower_priority', lambda: None)
    monkeypatch.setattr('decompnet.app.maintenance.slot', lambda: nullcontext())
    monkeypatch.setattr('decompnet.app.maintenance.checkpoint', lambda: None)
    monkeypatch.setattr(similar_matches, 'destination_supported', lambda *a, **kw: True)
    monkeypatch.setattr(net.twins, 'index_project', lambda proj: None)
    net.alike, net.tried = [], []
    monkeypatch.setattr(similar_matches, 'run', lambda t, slug, job, *, function_ids=None: net.alike.append(function_ids) or 0)

    def name(fid):
        return net.project_store(1).one('SELECT name FROM functions WHERE id=?', fid)['name']

    def try_pair(agent, proj, donor, fid):
        net.tried.append((name(donor), name(fid)))
        return 'miss'
    monkeypatch.setattr(net.twins, 'try_pair', try_pair)
    net.named = name
    return net


NEW = f'func_{BASE + 28 + 16:08X}'


def test_an_agents_split_tries_the_new_function_and_its_head_only(game):
    agent, _ = game.local_agent('a')
    game.split_function(agent, 'game', 'f', f'0x{BASE + 44:08X}')
    assert game.tried == [('twin', NEW)], "'other' has the same code but waits for the full pass"
    assert [[game.named(i) for i in ids] for ids in game.alike] == [['f', NEW]]
    assert not game.twins.jobs, 'the overview shows only full passes'


def test_a_boundary_repair_does_the_same(game):
    plan = boundary_repairs.preview(game, 'game', 'f', 'split_end', BASE + 44)
    boundary_repairs.apply(game, 'game', 'f', 'split_end', plan['revision'], plan['image'], BASE + 44, 'two functions')
    assert game.tried == [('twin', NEW)] and len(game.alike) == 1


def test_a_failed_batch_is_kept_for_another_try(game, monkeypatch):
    calls = []

    def fail_once(proj, ids):
        calls.append(set(ids))
        if len(calls) == 1:
            raise TimeoutError('fingerprints')
    monkeypatch.setattr(game.twins, '_try_new', fail_once)
    proj = game.project_row('game')
    game.twins.after_new(proj, game.twins.newest(proj) - 1)
    assert len(calls) == 2 and calls[0] == calls[1]


def test_nothing_for_matched_or_archived_functions(game):
    proj = game.project_row('game')
    game.twins.after_new(proj, game.twins.newest(proj), [1])
    assert game.tried == [] == game.alike
