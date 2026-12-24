"""An explicit operator split preserves original code and respects matches and active claims."""
import json
import struct
import time

import pytest

from decompnet.app.engine import RomNetwork
from decompnet.network import NetworkError


def project(tmp_path):
    net = RomNetwork(tmp_path / 'toy.db', tmp_path)
    words = [0x24080001, 0x03E00008, 0, 0x24090002, 0x03E00008, 0]
    image = struct.pack('<6I', *words)
    (tmp_path / 'game.bin').write_bytes(image)
    config = {'kind': 'rom', 'platform': 'ps', 'big_endian': False, 'compiler': {'toolchain': 'none', 'flags': []}, 'rom': {'file': 'game.bin', 'sha1': 'toy'},
              'segments': [{'name': 'main', 'rom_start': 0, 'rom_end': len(image), 'vram': 0x80010000}]}
    texts = ['addiu $t0, $zero, 1', 'jr $ra', 'nop', 'addiu $t1, $zero, 2', 'jr $ra', 'nop']
    asm = 'glabel combined\n' + '\n'.join(
        f'/* {i*4:06X} {0x80010000+i*4:08X} {word:08X} */ {text}'
        for i, (word, text) in enumerate(zip(words, texts))) + '\nendlabel combined\n'
    with net.store.tx() as db:
        db.execute('INSERT INTO projects(id,slug,name,root,config) VALUES(1,?,?,?,?)',
                   ('toy', 'toy', str(tmp_path), json.dumps(config)))
        db.execute('INSERT INTO functions(project_id,name,size,n_insns,target,relocs,asm,status,unit,vram,rom_offset,best_source) '
                   "VALUES(1,'combined',24,6,?,'[]',?,'open','main',2147549184,0,'obsolete whole draft')", (image, asm))
        db.execute("INSERT INTO symbols(project_id,name,address,size,kind) VALUES(1,'combined',2147549184,24,'func')")
    return net, image


def test_operator_split_preserves_both_function_bodies(tmp_path):
    net, image = project(tmp_path)
    net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')
    rows = net.store.all('SELECT * FROM functions ORDER BY rom_offset')
    assert len(rows) == 2
    assert b''.join(r['target'] for r in rows) == image
    assert all(r['status'] == 'open' for r in rows)
    assert rows[0]['best_source'] is None


def test_operator_split_refuses_active_claim(tmp_path):
    net, _ = project(tmp_path)
    agent, _ = net.local_agent('helper')
    with net.store.tx() as db:
        db.execute('INSERT INTO claims(function_id,agent_id,claimed_at,expires_at) '
                   'SELECT id,?,?,? FROM functions', (agent.id, time.time(), time.time() + 60))
    with pytest.raises(NetworkError, match='active claim'):
        net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')


def test_operator_split_refuses_matched_function(tmp_path):
    net, _ = project(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched'")
    with pytest.raises(NetworkError, match='matched'):
        net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')


def test_split_tail_does_not_take_the_heads_private_unit(tmp_path):
    """A private unit is one function's header (source_scope.py); the two halves still join back."""
    net, image = project(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET unit='local_source_1'")
    net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')
    assert net._function('combined', 'toy')['unit'] == 'local_source_1'
    assert net._function('second', 'toy')['unit'] == 'main'
    net.join_rom_functions('toy', ['combined', 'second'], 'one function after all')
    assert net._function('combined', 'toy')['target'] == image


def test_a_saved_layout_undoes_a_split_of_a_function_with_a_private_unit(tmp_path):
    from decompnet.app.saves import _join_saved_layout
    net, image = project(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET unit='local_source_1'")
    net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')
    _join_saved_layout(net, net._project('toy'), [{'name': 'combined', 'vram': 0x80010000, 'size': len(image)}])
    row, = net.store.all('SELECT * FROM functions')
    assert (row['target'], row['unit']) == (image, 'local_source_1')


@pytest.mark.parametrize('neighbour, unit', [('main', 'main'), ('second.c', 'second.c'), ('local_source_2', 'main')])
def test_an_added_function_takes_its_unit_from_where_it_is(tmp_path, neighbour, unit):
    """Any open function can anchor an address the split missed: its own unit says nothing about that code."""
    net, _ = project(tmp_path)
    net.split_rom_by_you('toy', 'combined', '0x8001000C', 'second')
    with net.store.tx() as db:
        db.execute("UPDATE functions SET unit='local_source_1' WHERE name='combined'")
        db.execute("UPDATE functions SET unit=?,size=8,target=substr(target,1,8) WHERE name='second'", (neighbour,))
    proj, anchor = net._project('toy'), net._function('combined', 'toy')
    from decompnet.rom.split import function_from_bytes
    new = function_from_bytes('third', bytes(4), 20, 0x80010014, 'main', False)
    net._add_function(proj, anchor, new, net.symbols(1), None, 'third')
    assert net._function('third', 'toy')['unit'] == unit
