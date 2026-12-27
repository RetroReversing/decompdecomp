import hashlib
import json
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_packed_selector
from decompnet.app.callback_symbol_evidence import _word
from decompnet.rom.match import R_MIPS_26

_SOURCE = """void vector(void *table, u32 selector, f32 *x, f32 *y, f32 *z) {
    u8 *byte = (u8 *)&selector;
    *x = *(f32 *)(*(u8 **)((u8 *)table + 4) + (byte[0] & 15) * 12);
    if (selector & 0x40000000) *x = 0.0f - *x;
    *y = *(f32 *)(*(u8 **)((u8 *)table + 4) + (byte[0] & 15) * 12 + 4);
    if (selector & 0x20000000) *y = 0.0f - *y;
    *z = *(f32 *)(*(u8 **)((u8 *)table + 4) + (byte[0] & 15) * 12 + 8);
    if (selector & 0x10000000) *z = 0.0f - *z;
}
"""


def _caller(start, callee, *, op=0x28):
    words = [
        _word(0x24, 8, 9, 0), _word(0x23, 10, 11, 4), _word(9, 29, 6, 0x24),
        _word(0x23, 11, 12, 4), _word(op, 29, 9, 4), _word(0x23, 29, 5, 4),
        _word(0x2B, 29, 4, 0x30), _word(0x2B, 29, 13, 0x10), _word(9, 29, 7, 0x28),
        (3 << 26) | ((callee >> 2) & 0x3FFFFFF), _word(0x2B, 16, 12, 0),
    ]
    return {
        'vram': start,
        'target': b''.join(word.to_bytes(4, 'big') for word in words),
        'relocs': json.dumps([[9 * 4, R_MIPS_26, callee]]),
    }


def test_packed_selector_requires_every_linked_caller_to_pass_a_byte(monkeypatch):
    monkeypatch.setattr(linked_packed_selector, '_selector_reader', lambda _: True)
    addr = 0x80010000
    fn = {'name': 'vector', 'vram': addr}
    callers = [_caller(0x80010100, addr), _caller(0x80010200, addr)]
    store = SimpleNamespace(all=lambda *args: callers)
    cfg = {'compiler': {'toolchain': 'ido-5.3'}}
    console = SimpleNamespace(big_endian=True)
    evidence = linked_packed_selector.evidence

    facts = evidence(store, {'id': 1}, cfg, console, fn, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'vector', callees='\n'.join(facts))[0]
    assert family == linked_packed_selector.FAMILY
    assert 'unsigned char index : 4;' in child
    assert 'sizeof(RepairPackedSelector) == 1' in child
    assert 'table->vectors[selector.index].z' in child
    assert '*z = 0.0f - *z;' in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])

    assert not evidence(store, {'id': 1}, {'compiler': {'toolchain': 'ido-7.1'}}, console, fn, _SOURCE)
    callers.append(_caller(0x80010300, addr, op=0x2B))
    assert not evidence(store, {'id': 1}, cfg, console, fn, _SOURCE)
    callers[:] = callers[:1]
    assert not evidence(store, {'id': 1}, cfg, console, fn, _SOURCE)


def test_packed_selector_rejects_unrelated_mask_or_header_conflict():
    emit = linked_packed_selector.variants
    digest = hashlib.sha256(_SOURCE.encode()).hexdigest()
    facts = f'/* decompdecomp packed selector: {digest} */'
    assert not emit(_SOURCE, 'vector', 'typedef int RepairPackedSelector;', facts)
    changed = _SOURCE.replace('0x10000000', '0x08000000')
    assert not emit(changed, 'vector', '', facts)
    digest = hashlib.sha256(changed.encode()).hexdigest()
    assert not emit(changed, 'vector', '', f'/* decompdecomp packed selector: {digest} */')
