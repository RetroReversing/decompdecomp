from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_text_cursor

_SOURCE = """s32 queue(s32, s32, s32, s32, s32);
extern void *owner;

void draw(s16 row) {
    s32 y;
    s32 offset;
    s32 text;
    s32 color;
    s16 selected;
    selected = row;
    text = *(s32 *)((s8 *)owner + 0x14C);
    y = 0x28;
    offset = 0;
    do {
        if ((selected * 0x10) == offset) {
            *(s32 *)((s8 *)owner + 0x1C) = *(s32 *)((s8 *)owner + 0x1C) + 1;
            color = 0;
            if ((*(s32 *)((s8 *)owner + 0x1C) & 0x10) || 0 == 1) {
                color = 6;
            }
            queue(text, 0x18, y, 0, color);
        } else {
            queue(text, 0x18, y, 0, 0);
        }
        offset += 0x10;
        text += 0x10;
        y += 8;
    } while (offset != 0x30);
}
"""


def test_linked_text_cursor_requires_the_owner_and_matched_prototype(monkeypatch):
    monkeypatch.setattr(linked_text_cursor, '_linked_owner', lambda _, addr: 8 if addr == 9 else None)
    monkeypatch.setattr(linked_text_cursor.linked_banked_text, '_linked', lambda _: True)
    def apply_color(rule, **context):
        assert rule == 'rule:overridden_default_into_else_arm'
        assert 'owner->blink += 1;' in context['source']
        return [('overridden_default_into_else_arm', context['source'] + '\n/* existing rule ran */\n')]
    monkeypatch.setattr(linked_text_cursor.library_registry, 'run_rule', apply_color)
    helper = 'void queue(const char *text, s32 x, s32 y, u16 layer, s16 color) {}'
    rows = [{'name': 'queue', 'vram': 9, 'matched_source': helper}]
    store = SimpleNamespace(all=lambda *args: rows)
    symbols = {'owner': 8}
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=symbols.get))
    args = (net, store, {'id': 1}, SimpleNamespace(big_endian=True), {'name': 'draw'})

    facts = linked_text_cursor.evidence(*args, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'draw', callees='\n'.join(facts))[0]
    assert family == linked_text_cursor.FAMILY
    assert 'void queue(const char *, s32, s32, u16, s16);' in child
    assert 'const char *text = owner->rows;' in child
    assert 'text += 16;' in child
    assert 'u32 blink;' in child
    assert '/* existing rule ran */' in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])
    assert not linked_text_cursor.variants(_SOURCE + '\n', 'draw', '', facts[0], '')
    assert not linked_text_cursor.variants(_SOURCE, 'draw', 'extern s32 owner;', facts[0], '')

    symbols['owner'] = 7
    assert not linked_text_cursor.evidence(*args, _SOURCE)
    symbols['owner'] = 8
    assert not linked_text_cursor.evidence(*args, _SOURCE.replace('text += 0x10;', 'text += 0x20;'))
    rows[0]['matched_source'] = helper.replace('const char *text', 's32 text')
    assert not linked_text_cursor.evidence(*args, _SOURCE)
