"""What Autopilot's lanes read from the whole game: read once for all of them, and again when it changes."""
import json
import struct
import threading
import time

from decompnet import arch
from decompnet.app import lookalike_donors, twin_inlined
from decompnet.app.engine.briefs import BriefMixin
from decompnet.store import Store, rows_of

WORDS = [0x27bdffe8, 0xafbf0014] + [0x24420001 + n for n in range(30)] + [0x8fbf0014, 0x03e00008, 0x27bd0018]
CODE = struct.pack(f'>{len(WORDS)}I', *WORDS)


def game(tmp_path, count=3):
    store = Store(tmp_path / 'db.sqlite3')
    with store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,description,arch,big_endian,root,config) VALUES(1,'g','G','','mips',1,'','{}')")
        for n in range(1, count + 1):
            db.execute("INSERT INTO functions(id,project_id,name,size,n_insns,target,relocs,asm,unit,vram,status) "
                       "VALUES(?,1,?,?,?,?,?,'','u',?,'open')",
                       (n, f'func_{n}', len(CODE), len(WORDS), CODE, json.dumps([[0, 5, 0x80001000]]), 0x80000000 + n * 0x100))
    return store


def status(store, fid, value):
    with store.tx() as db:
        db.execute('UPDATE functions SET status=?, matched_source=? WHERE id=?', (value, f'void func_{fid}(void) {{}}', fid))


def test_rows_read_in_one_step_are_the_rows_read_one_by_one(tmp_path):
    store = game(tmp_path)
    with store.tx() as db:
        db.execute("UPDATE functions SET name='é \"quoted\"', n_insns=NULL WHERE id=2")
    columns = ('id', 'name', 'n_insns', 'relocs')
    sql = 'SELECT * FROM functions WHERE project_id=?'
    assert rows_of(store, columns, sql, 1) == [{c: row[c] for c in columns} for row in store.all(sql, 1)]
    assert rows_of(store, columns, sql + ' AND id>99', 1) == []


def test_revisions_read_in_one_step_move_with_a_change(tmp_path):
    store = game(tmp_path)
    before = store.read_version('matched_evidence', 1)
    status(store, 1, 'matched')
    assert store.read_version('matched_evidence', 1) > before


def indexed_ids(store, shape):
    lookalike_donors._index(store, 1, shape, True, lookalike_donors.matched_version(store, 1))
    return {fid for fid, _ in lookalike_donors._indexes[id(store), 1][1]}


def test_look_alikes_are_read_again_only_when_the_matched_functions_change(tmp_path, monkeypatch):
    store = game(tmp_path)
    monkeypatch.setattr(lookalike_donors, '_indexes', type(lookalike_donors._indexes)())
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    reads = []
    real = store.in_one_step
    monkeypatch.setattr(store, 'in_one_step', lambda *a: reads.append(a) or real(*a))
    shape = arch.get('mips').code_shape
    proj = {'id': 1}
    status(store, 1, 'matched')
    assert indexed_ids(store, shape) == {1} and set(twin_inlined._indexed(store, proj, True)) == {1}
    with store.tx() as db:  # a draft saved on another function: not a change to what is matched
        db.execute("UPDATE functions SET best_score=5, best_source='x' WHERE id=3")
    del reads[:]
    assert indexed_ids(store, shape) == {1} and set(twin_inlined._indexed(store, proj, True)) == {1}
    assert not reads
    status(store, 2, 'matched')
    assert indexed_ids(store, shape) == {1, 2} and set(twin_inlined._indexed(store, proj, True)) == {1, 2}
    status(store, 1, 'open')
    assert set(twin_inlined._indexed(store, proj, True)) == {2}


def test_lanes_that_ask_at_once_share_one_build_of_the_cross_references(tmp_path, monkeypatch):
    store = game(tmp_path)

    class Net(BriefMixin):
        def __init__(self):
            self._xrefs = {}

        def project_store(self, project_id):
            return store

    net, built = Net(), []
    real = store.in_one_step

    def slow(*args):
        built.append(args)
        time.sleep(.05)
        return real(*args)
    monkeypatch.setattr(store, 'in_one_step', slow)
    seen = []
    threads = [threading.Thread(target=lambda: seen.append(net.xrefs({'id': 1}))) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(built) == 1 and len(seen) == 8 and all(refs is seen[0] for refs in seen)
    assert seen[0]['uses'] == {0x80000100: {0x80001000}, 0x80000200: {0x80001000}, 0x80000300: {0x80001000}}
    with store.tx() as db:
        db.execute("UPDATE functions SET relocs=? WHERE id=1", (json.dumps([[0, 5, 0x80002000]]),))
    net._xrefs.pop(1)  # as a split or a join does
    assert net.xrefs({'id': 1})['uses'][0x80000100] == {0x80002000}
