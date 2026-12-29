"""An N64 game's small data: its $gp from its own code (consoles/n64/small_data.py), its accesses named (rom/gp_data.py)."""
import json
import sqlite3
import struct
from contextlib import contextmanager
from types import SimpleNamespace

from decompnet.consoles.n64.small_data import find_gp, record
from decompnet.rom import gp_data
from decompnet.rom.split import Segment

LUI, ADDIU, LW = 0x3c1c8015, 0x279c05b0, 0x8f820a4c  # lui $gp; addiu $gp; lw $v0, 0xa4c($gp)


def found(*words):
    code = struct.pack(f'>{len(words)}I', *words)
    return find_gp(code, [Segment(rom_start=0, rom_end=len(code), vram=0x80000400, name='main')])


def test_gp_is_what_every_pair_in_the_code_gives_it():
    many = [LW] * 32
    assert found(LUI, ADDIU, *many) == 0x801505b0
    assert found(LUI, 0, ADDIU, *many, LUI, ADDIU) == 0x801505b0
    assert found(LUI, ADDIU, LW) == 0  # (hardly used: data that reads as code)
    assert found(LUI, ADDIU, *many, LUI, ADDIU + 4) == 0  # (two values: not one small data area)
    assert found(*many) == 0
    assert found(0x3c1c00ff, 0x279c00ff, *many) == 0  # (no address in RAM: data read as code)


def test_the_listing_names_what_is_reached_through_gp():
    asm = 'lw         $a0, 0xA4C($gp)\nsb $v0, -0x10($gp)\naddiu $a0, $gp, 0xA58\nlw $a1, 4($sp)'
    names = {0x80150ffc: ('D_80150FFC', 0), 0x801505a0: ('D_801505A0', 0), 0x80151008: ('D_80151004', 4)}
    out = gp_data.named(asm, 0x801505b0, names.get)
    assert 'lw         $a0, %gp_rel(D_80150FFC)($gp)' in out
    assert 'sb $v0, %gp_rel(D_801505A0)($gp)' in out
    assert 'addiu $a0, $gp, %gp_rel(D_80151004 + 0x4)' in out and 'lw $a1, 4($sp)' in out
    assert gp_data.used(asm) and not gp_data.used('lw $a1, 4($sp)')


def test_an_older_project_gets_its_gp_once(tmp_path):
    words = struct.pack('>34I', LUI, ADDIU, *[LW] * 32)
    (tmp_path / 'rom.z64').write_bytes(words)
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    cfg = {'kind': 'rom', 'gp': 0, 'rom': {'file': 'rom.z64'},
           'segments': [{'rom_start': 0, 'rom_end': len(words), 'vram': 0x80000400, 'name': 'main'}]}
    db.execute('CREATE TABLE projects(id INTEGER, config TEXT, root TEXT)')
    db.execute('INSERT INTO projects VALUES(1, ?, ?)', (json.dumps(cfg), str(tmp_path)))

    class Store:
        @contextmanager
        def tx(self):
            yield db
    bumped = []
    net = SimpleNamespace(project_row=lambda slug: db.execute('SELECT * FROM projects').fetchone(),
                          project_store=lambda pid: Store(), bump_generation=bumped.append)
    assert record(net, 'game', log=lambda line: None) == 0x801505b0
    saved = json.loads(db.execute('SELECT config FROM projects').fetchone()['config'])
    assert saved['gp'] == 0x801505b0 and saved['gp_read'] and bumped == [1]
    assert record(net, 'game') == 0
