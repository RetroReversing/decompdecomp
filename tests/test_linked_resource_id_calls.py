from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_resource_id_calls

_SOURCE = """M2C_UNK release(u16);
M2C_UNK acquire(u16, u16, s32);
extern u16 left;
extern u16 right;
void load(u16 *prev, u16 *next) {
    u8 marks[0x100];
    s32 n;
    u16 old_id;
    u16 new_id;

    old_id = *prev;
    prev += 1;
    if (marks[old_id] == 2) {
        release(old_id);
        n = left + right + 1;
    }
    new_id = *next;
    next += 1;
    if (marks[new_id] == 1) {
        acquire(new_id, new_id, n);
        n = left + right + 1;
    }
}
"""


def test_linked_resource_id_calls_require_both_matched_void_contracts(monkeypatch):
    linked = {(1, 2, 4), (2, 1, 5)}
    monkeypatch.setattr(linked_resource_id_calls, '_linked_call', lambda _, *args: args in linked)
    rows = [
        {'name': 'release', 'vram': 1, 'matched_source': 'void release(s32 id) {}'},
        {'name': 'acquire', 'vram': 2, 'matched_source': 'void acquire(s32 id) {}'},
    ]
    store = SimpleNamespace(all=lambda *args: rows)
    args = (store, {'id': 1}, SimpleNamespace(big_endian=True), {'name': 'load'})

    facts = linked_resource_id_calls.evidence(*args, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'load', callees='\n'.join(facts))[0]
    assert family == linked_resource_id_calls.FAMILY
    assert 'void release(s32);' in child
    assert 'void acquire(s32);' in child
    assert 'acquire(new_id);' in child
    assert 'n = left + right + 1;' in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])

    assert not linked_resource_id_calls.evidence(*args, _SOURCE.replace('new_id, new_id, n', 'new_id, new_id++, n'))
    linked.remove((2, 1, 5))
    assert not linked_resource_id_calls.evidence(*args, _SOURCE)
    linked.add((2, 1, 5))
    rows[1]['matched_source'] = 's32 acquire(s32 id) {}'
    assert not linked_resource_id_calls.evidence(*args, _SOURCE)
