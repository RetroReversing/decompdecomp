"""Functions an import left between two recovered overlay bodies (LEGO Racers' second overlay had 48 of them): found by
split_function though another overlay has code at the same addresses, and mapped, so exports and boundary tools take them."""
import json

import rabbitizer

from decompnet.app.engine import RomNetwork
from decompnet.rom.export import _export_segments, _segments
from decompnet.rom.reviewed import covered
from decompnet.rom.split import AsmLine, RomFunction, function_asm

BASE = 0x80100000
JR_RA, NOP, LOAD, BRANCH = 0x03E00008, 0, 0x8C820710, 0x10400002
LEAF = [JR_RA, NOP]
LONG = [LOAD, BRANCH, NOP, LOAD, JR_RA, NOP]


def seg(name, lo, hi, vram, scope='slot'):
    return {'name': name, 'rom_start': lo, 'rom_end': hi, 'vram': vram, 'exclusive_ram_id': scope}


def test_covered_grows_the_segment_before_and_takes_over_the_ones_it_runs_through():
    parts = [seg('a', 0, 8, BASE), seg('b', 32, 40, BASE + 32), seg('other', 64, 72, 0x80200000)]
    assert [(s['rom_start'], s['rom_end']) for s in covered(parts, 8, 20, BASE + 8)] == [(0, 20), (32, 40), (64, 72)]
    assert [(s['rom_start'], s['rom_end']) for s in covered(parts, 8, 40, BASE + 8)] == [(0, 40), (64, 72)]
    apart = covered(parts, 12, 20, BASE + 12)
    assert apart[1] == seg('code_8010000C', 12, 20, BASE + 12)
    assert covered(parts, 60, 68, BASE + 60) is parts  # it would cross another mapping
    assert covered(parts, 0, 8, BASE) is parts


def test_an_export_takes_functions_recorded_in_a_raw_gap():
    code = lambda name, start: {'name': name, 'type': 'code', 'start': start, 'vram': BASE + start,
                                'exclusive_ram_id': 'slot', 'subsegments': [[start, 'c', name]]}
    config = {'segments': [code('a', 0), {'type': 'bin', 'start': 8}, code('b', 32), {'type': 'bin', 'start': 40}, [64]]}
    rows = [{'name': n, 'vram': BASE + lo, 'rom_offset': lo, 'size': size, 'status': 'open', 'gone_mark': None}
            for n, lo, size in [('a', 0, 8), ('next', 8, 8), ('apart', 20, 8), ('over', 28, 12)]]
    out = [(s['type'], s['start'], s['end']) for s in _segments(_export_segments(config, rows))]
    assert out == [('code', 0, 16), ('bin', 16, 20), ('code', 20, 28 + 12), ('bin', 40, 64)]


def test_split_function_adds_a_gap_function_another_overlay_shares_addresses_with(tmp_path, monkeypatch):
    first, second = LEAF + LONG + LEAF, LEAF * 6
    image = b''.join(w.to_bytes(4, 'big') for w in first + second)
    (tmp_path / 'rom.z64').write_bytes(image)
    net = RomNetwork(tmp_path / 'db', tmp_path)
    after = 4 * len(LEAF + LONG)
    cfg = {'kind': 'rom', 'platform': 'n64', 'big_endian': True, 'gp': 0, 'rom': {'file': 'rom.z64', 'sha1': ''},
           'compiler': {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-O2']},
           'segments': [seg('a', 0, 8, BASE), seg('b', after, after + 8, BASE + after),
                        seg('c', 4 * len(first), len(image), BASE, 'other')]}
    # `inside` is the other overlay's, at an address in the middle of the missing body.
    rows = [('before', 0, BASE), ('behind', after, BASE + after), ('inside', 4 * len(first) + 16, BASE + 16)]
    with net.store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,root,arch,big_endian,config) VALUES(1,'game','Game',?,'mips',1,?)",
                   (str(tmp_path), json.dumps(cfg)))
        db.execute("INSERT INTO context_versions(project_id,version,header,created_at) VALUES(1,1,'',0)")
        for name, rom, vram in rows:
            lines = [AsmLine(rom + 4 * i, vram + 4 * i, w, rabbitizer.Instruction(w).getOpcodeName(), '') for i, w in enumerate(LEAF)]
            db.execute("INSERT INTO functions(project_id,name,vram,rom_offset,size,n_insns,target,relocs,asm,unit,status) "
                       "VALUES(1,?,?,?,8,2,?,'[]',?,'code','open')",
                       (name, vram, rom, image[rom:rom + 8], function_asm(RomFunction(name, vram, rom, 'code', lines, None))))
    monkeypatch.setattr(net, 'regression_test', lambda *args, **kwargs: [])
    agent, _ = net.local_agent('claude-opus-1')
    assert net.split_function(agent, 'game', 'before', f'0x{BASE + 8:08X}').startswith('✅ new function')
    row = net._function(f'func_{BASE + 8:08X}', 'game')
    assert (row['rom_offset'], row['size']) == (8, 4 * len(LONG))
    parts = net.cfg(net._project('game'))['segments']
    assert [(s['rom_start'], s['rom_end']) for s in parts][0] == (0, after)

    # One added before split_function mapped what it adds: its claim maps it, so the judge can read its jump table.
    net._update_cfg('game', lambda c: c.__setitem__('segments', cfg['segments']))
    proj = net._project('game')
    assert not hasattr(net.reader(proj, net._function(row['name'], 'game')), 'own_image')
    net.claim_row(agent, 'game', row['name'])
    assert net.cfg(net._project('game'))['segments'] == parts
    assert net.reader(net._project('game'), net._function(row['name'], 'game')).own_image(BASE, 4) == image[:4]
