import hashlib
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_banked_text

_SOURCE = """extern u8 bank;
extern s16 count[];
int strlen(char *a0);
M2C_UNK sprintf(s32, M2C_UNK *, s8 *, s16);
extern M2C_UNK table;
extern s32 cursor;

void draw(s8 *text, s32 x, s32 y, s16 layer, s16 color) {
    s16 *slot;
    void *entry;
    entry = (bank * 0x1400) + ((u16) count[bank] * 0x14) + (s8 *)&table;
    M2C_FIELD(entry, s32 *, 0) = (s32) cursor;
    M2C_FIELD(entry, s32 *, 4) = x;
    M2C_FIELD(entry, s32 *, 8) = y;
    M2C_FIELD(entry, s16 *, 0xC) = layer;
    M2C_FIELD(entry, s16 *, 0x10) = 0xFF;
    M2C_FIELD(entry, s16 *, 0xE) = color;
    sprintf(cursor, "%s", text, layer);
    cursor = cursor + strlen(text) + 1;
    slot = &count[bank];
    *slot = (u16) *slot + 1;
}
"""


def test_banked_text_evidence_requires_one_exact_string_conversion(monkeypatch):
    monkeypatch.setattr(linked_banked_text, '_linked', lambda _: (1, 2, 3, 4, 5, 6, 7))
    monkeypatch.setattr(linked_banked_text, '_verified_sdk', lambda *args: True)
    symbols = SimpleNamespace(resolve=dict(zip(('bank', 'count', 'table', 'cursor'), (1, 2, 3, 4))).get)
    rows = [dict(name='sprintf', vram=6), dict(name='strlen', vram=7, status='matched')]
    store = SimpleNamespace(all=lambda *args: rows)
    observed = {(5, 3): b'%s\0'}
    net = SimpleNamespace(symbols=lambda _: symbols, reader=lambda *args: lambda *key: observed.get(key))
    args = (net, store, {'id': 1}, {}, SimpleNamespace(big_endian=True), {'name': 'draw'})

    facts = linked_banked_text.evidence(*args, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'draw', callees='\n'.join(facts))[0]
    assert family == linked_banked_text.FAMILY
    assert 'sprintf(cursor, "%s", text);' in child
    assert 'entry->layer = layer;' in child
    assert 'entry->alpha = 0xFF;' in child
    assert 'cursor += strlen(text) + 1;' in child
    assert 'count[bank] += 1;' in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])

    affected = _SOURCE.replace('text, layer);', 'text, layer++);')
    assert not linked_banked_text.evidence(*args, affected)
    observed[5, 3] = b'%d\0'
    assert not linked_banked_text.evidence(*args, _SOURCE)
    observed[5, 3] = b'%s!'
    assert not linked_banked_text.evidence(*args, _SOURCE)


def test_banked_text_rejects_stale_evidence_and_header_conflicts():
    digest = hashlib.sha256(_SOURCE.encode()).hexdigest()
    facts = f'/* decompdecomp banked text format: {digest} */'
    emit = linked_banked_text.variants
    assert not emit(_SOURCE + '\n', 'draw', '', facts)
    assert not emit(_SOURCE, 'draw', 'extern void *cursor;', facts)
