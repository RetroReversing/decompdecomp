import hashlib

from decompnet.app import capture_followup_repairs, project_timer_scale, sdk_nested_formatter

_SOURCE = '''
extern void *state;
extern void *active;
extern char times[];
extern char levels[];
extern void apply(s32, s32, s32);
extern void advance(void);

void tick(void) {
    s16 level;
    void *unused;
    s8 *temp;
    active = *(void **)((s8 *)state + 0xC);
    *(s32 *)((s8 *)state + 0x1C) = *(s16 *)(times + *(u16 *)((s8 *)active + 0x22) * 2) & 0xFF;
    *(s32 *)((s8 *)state + 0x1C) = (*(s32 *)((s8 *)state + 0x1C) * 3125) << 4;
    temp = (s8 *)active;
    *(u16 *)((s8 *)state + 0x120) = *(u16 *)(levels + *(u16 *)(temp + 0x22) * 0x16);
    level = *(s16 *)((s8 *)state + 0x120);
    if (level == 0) {
        *(u16 *)((s8 *)state + 0x120) = 0x64;
    } else {
        *(u16 *)((s8 *)state + 0x120) = level * 0xA;
    }
    apply(9, 3, 0x20);
    *(void (**)(void))state = advance;
}
'''


def test_bounded_scale_composes_only_for_the_witnessed_source_and_call():
    proof = f'/* decompdecomp project timer scale: {hashlib.sha256(_SOURCE.encode()).hexdigest()} 3 32 9 */'

    def repair(source=_SOURCE, header='', context=proof):
        return dict(capture_followup_repairs.variants(source, 'tick', header, context)).get(project_timer_scale.FAMILY)

    child = repair()
    assert child
    assert 's16 apply(s16, s16, s16);' in child
    assert 'active = state->mC;' in child
    assert 'state->m1C = times[active->m22] & 0xFF;' in child
    assert 'state->m1C *= 50000;' in child
    assert 'char m2[0x14];' in child and 'state->m120 = levels[active->m22].m0;' in child
    assert 'apply(3, 32, 9);' in child and 'state->m0 = advance;' in child
    assert project_timer_scale.without_facts(proof) == ''
    assert not repair(context='')
    assert not repair(header='extern void *state;')
    assert not repair(_SOURCE.replace('0xFF', '0xFFFF'))
    assert not repair(_SOURCE.replace('0x16', '0x14'))
    assert not repair(_SOURCE.replace('apply(9, 3, 0x20)', 'apply(9, 3, value())'))


def test_callback_slot_witness_needs_first_field_and_same_owner():
    matched = '''typedef struct State { void (*next)(void); s32 timer; } State;
extern State *global_state;
void tick(void) { global_state->next = &advance; }'''
    assert sdk_nested_formatter._typed_callback_store(matched, 'global_state')
    assert not sdk_nested_formatter._typed_callback_store(matched, 'other_state')
    assert not sdk_nested_formatter._typed_callback_store(
        matched.replace('void (*next)(void);', 's32 earlier; void (*next)(void);'), 'global_state',
    )
    assert not sdk_nested_formatter._typed_callback_store(
        matched.replace('void (*next)(void);', 's32 (*next)(s32);'), 'global_state',
    )
