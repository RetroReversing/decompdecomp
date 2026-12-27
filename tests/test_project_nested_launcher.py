import hashlib

from decompnet.app import capture_followup_repairs, project_nested_launcher
from decompnet.seeds import M2C_MACROS


def test_fourth_launcher_argument_must_die_on_both_entry_paths():
    words = [0] * 91
    words[8] = 0x15C20003  # branch to the allocation path
    words[10] = 0x1000004C  # early return to the common epilogue
    words[15] = 0x8C470000  # lw a3, 0(v0)
    words[89] = 0x03E00008  # jr ra
    assert project_nested_launcher._unused_entry_a3(words)
    for index in (2, 9, 11, 16, 90):  # includes the MIPS I load delay and early return-path slots
        altered = words.copy()
        altered[index] = 0x00E01025  # or v0, a3, zero
        assert not project_nested_launcher._unused_entry_a3(altered)
    altered = words.copy()
    altered[8] = 0x15C20007  # bypass the replacement load
    assert not project_nested_launcher._unused_entry_a3(altered)
    altered = words.copy()
    altered[2] = 0x0C004000  # call before replacement
    assert not project_nested_launcher._unused_entry_a3(altered)
    assert not project_nested_launcher._unused_entry_a3(words[:20])


_SOURCE = M2C_MACROS + '''
M2C_UNK launch_job(M2C_UNK *, M2C_UNK, M2C_UNK, void **);
extern M2C_UNK parameters;
extern void *state;
extern void *active;
extern M2C_UNK advance;
extern M2C_UNK setup;

void tick(void) {
    void *child;
    child = M2C_FIELD(state, M2C_UNK **, 0xC);
    active = child;
    M2C_FIELD(state, s16 *, 0x74) = (s16) M2C_FIELD(child, s16 *, 0x74);
    launch_job(&setup, 0x1340, 1, &active);
    M2C_FIELD(state, s16 *, 0x22) = 1;
    M2C_FIELD(state, f32 *, 0x64) = 0.0f;
    M2C_FIELD(state, M2C_UNK **, 0x120) = &parameters;
    M2C_FIELD(state, f32 *, 0x128) = 0.0f;
    M2C_FIELD(state, f32 *, 0x12C) = 0.0f;
    M2C_FIELD(state, f32 *, 0x124) = 1.0f;
    M2C_FIELD(state, s16 *, 0x80) = 0;
    M2C_FIELD(&parameters, s16 *, 0) = 3;
    M2C_FIELD(&parameters, s16 *, 0x58) = 8;
    M2C_FIELD(&parameters, s16 *, 0x5A) = 8;
    M2C_FIELD(&parameters, s16 *, 0x5C) = 6;
    M2C_FIELD(state, u16 *, 0x158) = (u16) M2C_FIELD(active, u16 *, 0x16A);
    M2C_FIELD(state, M2C_UNK **, 0) = &advance;
}
'''


def test_project_launcher_rewrite_keeps_field_types_and_requires_same_source_witness():
    body = _SOURCE[_SOURCE.index('{', _SOURCE.index('void tick')):].rstrip()
    proof = f'/* decompdecomp project nested launcher: {hashlib.sha256(body.encode()).hexdigest()} */'

    def repair(source=_SOURCE, header='', context=proof):
        return dict(capture_followup_repairs.variants(source, 'tick', header, context)).get(
            project_nested_launcher.FAMILY,
        )

    child = repair()
    assert child
    assert 'void *launch_job(void (*)(void), u32, s32);' in child
    assert 'void setup(void);\n' in child and 'void advance(void);\n' in child
    assert 'active = state->mC;' in child and 'state->m74 = active->m74;' in child
    assert 'launch_job(setup, 0x1340, 1);' in child
    assert 'state->m120 = &parameters;' in child and 'parameters.m5C = 6;' in child
    assert 'state->m158 = active->m16A;' in child
    assert 'void (*m0)(void);' in child and 'state->m0 = advance;' in child
    assert not repair(context='')
    assert not repair(header='extern void *state;')
    assert not repair(_SOURCE.replace('0x1340', '0x1342'))
    assert not repair(_SOURCE.replace('s16 *, 0x5C', 's16 *, 0x5E'))
    assert not repair(_SOURCE.replace('#define M2C_CARRY 0', '#define M2C_CARRY 1'))
    assert not repair(_SOURCE.replace('void *child;', 'void *volatile child;'))
    assert project_nested_launcher.without_facts(proof) == ''
