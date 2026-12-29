"""A raw overlay switch keeps its verified native references without changing code."""
import hashlib
import json
import time
from types import SimpleNamespace

import pytest

from decompnet.app import switch_relocations
from decompnet.app.engine import RomNetwork
from decompnet.app.switch_relocations import recover, repair_open
from decompnet.network import NetworkError
from decompnet.rom import match
from decompnet.rom.split import Segment

BASE = 0x80001000
TABLE = 0x80001100


def words(*values):
    return b''.join(value.to_bytes(4, 'big') for value in values)


def fixture(entries=(BASE + 36, BASE + 44), relocs=(), owner=True):
    code = words(0x2c620002, 0x1040000b, 0, 0x00031080, 0x3c018000, 0x00220821,
                 0x8c221100, 0x00400008, 0, 0x03e00008, 0, 0x03e00008, 0, 0x03e00008, 0)
    table = words(*entries)
    image = code.ljust(256, b'\0') + table

    def read(address, size):
        # The ordinary reader could resolve a sibling bank's contents; the
        # scoped fallback alone is eligible for an overlay target.
        return words(BASE - 4, BASE + 4)

    read.own_image = lambda address, size: table if (address, size) == (TABLE, 8) else None
    net = SimpleNamespace(
        _rom=lambda proj: (image, [Segment('overlay', 0, len(code), BASE, 'bank')] if owner else []),
        reader=lambda proj, row: read,
        cfg=lambda proj: {'rom': {'sha1': 'synthetic'}},
    )
    target = match.RomTarget('switcher', BASE, code, list(relocs))
    return net, target


def test_recovers_exact_pair_for_shifted_candidate_references():
    net, target = fixture()
    updated = recover(net, {'arch': 'mips'}, {'rom_offset': 0}, target)
    assert updated.code is target.code and not target.relocs
    assert updated.relocs == [(16, match.R_MIPS_HI16, TABLE), (24, match.R_MIPS_LO16, TABLE)]

    # The candidate moved both relocations by a word. The raw fallback has
    # no LUI at that offset; placed section references use the proven pair.
    linker = object.__new__(match._Linker)
    linker.target = updated
    linker.target_at = {off: (kind, addr) for off, kind, addr in updated.relocs}
    linker.prepared = {}
    linker.prepared_name = lambda ref: None
    linker.holds_own_word = lambda section, offset, base: (section, offset, base) == (3, 0, TABLE)
    refs = [
        {'off': 20, 'type': match.R_MIPS_HI16, 'symbol': 1, 'section': 3, 'section_off': 0},
        {'off': 28, 'type': match.R_MIPS_LO16, 'symbol': 1, 'section': 3, 'section_off': 0},
    ]
    linker.section_bases(refs, 1, None)
    assert linker.bases == {3: TABLE}
    for k, ref in enumerate(refs):
        assert linker._raw_ref(refs, k) is None
        assert linker.section_place(3, 0, ref['type']) == TABLE


def test_switch_extent_records_scoped_reads_for_the_verifier():
    net, target = fixture()
    reader = net.reader({}, {})
    linker = object.__new__(match._Linker)
    linker.target = target
    linker.read = lambda address, size: None
    linker.required_data_reads = []
    linker.missing_data_reads = []
    assert linker.switch_extent(TABLE, {0, 4}, own_image=reader.own_image) == 8
    assert linker.required_data_reads == [(TABLE, 8, words(BASE + 36, BASE + 44))]
    assert linker.missing_data_reads == []


@pytest.mark.parametrize('kwargs', [
    {'entries': (BASE + 36, BASE + 60)},
    {'entries': (BASE + 36, BASE + 45)},
    {'relocs': [(16, match.R_MIPS_HI16, TABLE + 4)]},
    {'owner': False},
])
def test_bad_or_conflicting_switch_evidence_is_ignored(kwargs):
    net, target = fixture(**kwargs)
    assert recover(net, {'arch': 'mips'}, {'rom_offset': 0}, target) is target


def test_raw_add_and_metadata_only_recovery_share_the_proof(tmp_path, monkeypatch):
    _, target = fixture()
    anchor = words(0x03e00008, 0)
    image = (anchor + target.code).ljust(264, b'\0') + words(BASE + 36, BASE + 44)
    (tmp_path / 'rom.z64').write_bytes(image)
    net = RomNetwork(tmp_path / 'db', tmp_path)
    monkeypatch.setattr(net.twins, 'after_new', lambda *args, **kwargs: None)
    cfg = {'kind': 'rom', 'platform': 'n64', 'big_endian': True, 'gp': 0, 'rom': {'file': 'rom.z64', 'sha1': hashlib.sha1(image).hexdigest()},
           'compiler': {'toolchain': 'ido-5.3', 'flags': ['-O2']},
           'segments': [{'name': 'segment', 'rom_start': 0, 'rom_end': 8 + len(target.code),
                         'vram': BASE - 8, 'exclusive_ram_id': 'bank'}]}
    with net.store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,root,arch,big_endian,config) VALUES(1,'game','Game',?,'mips',1,?)",
                   (str(tmp_path), json.dumps(cfg)))
        db.execute("INSERT INTO context_versions(project_id,version,header,created_at) VALUES(1,1,'',0)")
        db.execute("INSERT INTO functions(project_id,name,vram,rom_offset,size,n_insns,target,relocs,asm,unit,status) "
                   "VALUES(1,'anchor',?,0,8,2,?,'[]','','segment','matched')", (BASE - 8, anchor))
    worker, _ = net.local_agent('worker')
    assert '60 bytes' in net.split_function(worker, 'game', 'anchor', f'0x{BASE:08X}', 'switcher')
    stored = dict(net._function('switcher', 'game'))
    assert json.loads(stored['relocs']) == [[16, 5, TABLE], [24, 6, TABLE]]

    # Model a raw discovery saved before metadata recovery existed.
    neighbor = dict(net._function('anchor', 'game'))
    with net.store.tx() as db:
        db.execute("UPDATE functions SET relocs='[]' WHERE id=?", (stored['id'],))
        db.execute('INSERT INTO claims VALUES(?,?,?,?)', (stored['id'], worker.id, time.time(), time.time() + 600))
    with pytest.raises(NetworkError, match='claim'):
        repair_open(net, 'game', 'switcher')
    with net.store.tx() as db:
        db.execute('DELETE FROM claims WHERE function_id=?', (stored['id'],))
    def change_during_proof(*args):
        result = recover(*args)
        with net.store.tx() as db:
            db.execute("UPDATE functions SET relocs=? WHERE id=?", (json.dumps([[0, 4, BASE]]), stored['id']))
        return result

    with monkeypatch.context() as change:
        change.setattr(switch_relocations, 'recover', change_during_proof)
        with pytest.raises(NetworkError, match='changed'):
            repair_open(net, 'game', 'switcher')
    with net.store.tx() as db:
        db.execute("UPDATE functions SET relocs='[]' WHERE id=?", (stored['id'],))
        db.execute("INSERT INTO attempts(function_id,score,compiled,context_version,source,created_at) "
                   "VALUES(?,100,1,1,'prior source',?)", (stored['id'], time.time()))
    attempts = net.store.all('SELECT * FROM attempts WHERE function_id=?', stored['id'])
    generation = net._generation.get(1, 0)
    assert repair_open(net, 'game', 'switcher')['added'] == [[16, 5, TABLE], [24, 6, TABLE]]
    assert dict(net._function('switcher', 'game')) == stored
    assert dict(net._function('anchor', 'game')) == neighbor
    assert net._generation[1] > generation
    assert net.store.all('SELECT * FROM attempts WHERE function_id=?', stored['id']) == attempts
    assert not repair_open(net, 'game', 'switcher')['added']
