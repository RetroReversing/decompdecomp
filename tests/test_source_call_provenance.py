import json
import struct
from types import SimpleNamespace

from decompnet.app.source_call_provenance import hints


def program(*words):
    return struct.pack(f'>{len(words)}I', *words)


def test_missing_call_provenance_checks_join_and_linked_callee():
    producer, intermediary, sink = 0x80001000, 0x80002000, 0x80003000
    store_address = 0x80004000

    def call(address):
        return 0x0c000000 | ((address & 0x0fffffff) >> 2)

    body = [
        0x27bdfff0,                    # addiu sp, sp, -16
        call(producer), 0,
        0x10400004, 0xafa20008,        # beqz v0, join; sw v0, 8(sp)
        call(intermediary), 0,
        0,                             # fallthrough
        0x8fa40008,                    # join: lw a0, 8(sp)
        0x3c088000, 0xad004000,        # lui t0, 0x8000; sw zero, 0x4000(t0)
        call(sink), 0,
        0x03e00008, 0,
    ]
    target = dict(vram=0x80000100, target=program(*body), relocs=json.dumps([[4, 4, producer], [44, 4, sink]]))
    sink_body = [0x3c088000, 0x8d094000, 0xad044004, 0x03e00008, 0]
    callee = dict(vram=sink, name='consume', target=program(*sink_body), relocs='[]')

    def find_callee(sql, project_id, address):
        assert project_id == 1
        return [callee] if address == sink else []

    net = SimpleNamespace(
        is_rom=lambda _: True,
        cfg=lambda _: {},
        console=lambda _: SimpleNamespace(big_endian=True),
        project_store=lambda _: SimpleNamespace(all=find_callee),
    )
    proj = dict(id=1)
    comparison = dict(missing_calls={'consume': 1}, target={'calls': ['consume']})
    report = hints(net, proj, target, comparison)
    assert len(report) == 1
    assert 'consume at +0x2c' in report[0]
    assert 'call at +0x4' in report[0]
    assert f'0x{store_address:08x}' in report[0]

    alternate = body.copy()
    alternate[7] = 0xafa00008  # overwrite the result on one path
    assert not hints(net, proj, {**target, 'target': program(*alternate)}, comparison)
    wrong_link = json.dumps([[4, 4, producer], [44, 4, intermediary]])
    assert not hints(net, proj, {**target, 'relocs': wrong_link}, comparison)
    sink_body[1] += 4  # reads a different word
    callee['target'] = program(*sink_body)
    assert not hints(net, proj, target, comparison)
    assert not hints(net, proj, target, {'missing_calls': {}})
