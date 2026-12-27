import hashlib
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_packed_selector_call

_SOURCE = """s32 decode(void *, s32, f32 *, f32 *, f32 *);
extern s32 table;
extern u8 *owner;
extern u8 *child_slot;
void scene(void) {
    s32 raw;
    u8 selector;
    void *saved;
    f32 x;
    f32 y;
    f32 z;
    u8 *dest;
    u8 *child;
    u8 *payload;

    child = *(u8 **)(owner + 0xC);
    child_slot = child;
    selector = **(u8 **)(payload + 0x44);
    dest = owner + 0x120;
    payload = child + 0x120;
    *(s32 *)(dest + 4) = (s32)&table;
    *(u8 *)(payload + 0x6A) = *(u8 *)(payload + 0x6A) + 1;
    saved = dest;
    child_slot = *(u8 **)(*(u8 **)(owner + 0xC) + 0xC);
    raw = (u32)selector << 24;
    decode(dest, selector, &x, &y, &z);
    apply(saved, x, y, z);
}
"""


def test_packed_selector_call_requires_linked_decoder_and_scene_globals(monkeypatch):
    monkeypatch.setattr(linked_packed_selector_call, '_selector_reader', lambda row: row['vram'] == 4)
    monkeypatch.setattr(linked_packed_selector_call, '_native', lambda _, addr: (1, 2, 3) if addr == 4 else None)
    addresses = {'owner': 1, 'child_slot': 2, 'table': 3}
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=addresses.get))
    rows = [{'name': 'decode', 'vram': 4}]
    store = SimpleNamespace(all=lambda *args: rows)
    cfg = {'compiler': {'toolchain': 'ido-5.3'}}
    args = (net, store, {'id': 1}, cfg, SimpleNamespace(big_endian=True), {'name': 'scene', 'vram': 5})

    facts = linked_packed_selector_call.evidence(*args, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'scene', callees='\n'.join(facts))[0]
    assert family == linked_packed_selector_call.FAMILY
    assert child.index('payload = child + 0x120;') < child.index('selector = **')
    assert 'void decode(void *, RepairPackedSelector, f32 *, f32 *, f32 *);' in child
    assert 'RepairPackedSelector selector;' in child
    assert 'decode(dest, selector, &x, &y, &z);' in child
    assert 'apply(saved, x, y, z);' in child
    assert 'raw =' not in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])

    addresses['table'] = 7
    assert not linked_packed_selector_call.evidence(*args, _SOURCE)
    addresses['table'] = 3
    rows[0]['vram'] = 7
    assert not linked_packed_selector_call.evidence(*args, _SOURCE)


def test_packed_selector_call_rejects_stale_or_escaping_operands():
    emit = linked_packed_selector_call.variants
    def facts(s):
        digest = hashlib.sha256(s.encode()).hexdigest()
        return f'/* decompdecomp packed selector call: {digest} */'

    assert not emit(_SOURCE + '\n', 'scene', '', facts(_SOURCE))
    assert not emit(_SOURCE, 'scene', 's32 decode();', facts(_SOURCE))
    escaped = _SOURCE.replace('apply(saved, x, y, z);', 'apply(saved, x, y, raw);')
    assert not emit(escaped, 'scene', '', facts(escaped))
