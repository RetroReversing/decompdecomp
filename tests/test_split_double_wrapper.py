import struct

from decompnet.app import capture_followup_repairs, split_double_wrapper

SOURCE = """typedef struct { f32 high; f32 low; } Parts;
f32 compute(f32 x, f32 y);

void wrapper(Parts *dst, Parts *src) {
    f32 value;
    value = compute(src->high, src->low);
    dst->low = value;
}
"""
WRAPPER = 0x80004000
CALLEE = 0x80005000


def code(*words):
    return struct.pack(f'>{len(words)}I', *words)


def jal(address):
    return 0x0C000000 | ((address >> 2) & 0x03FFFFFF)


def caller_target(stack_slot=16, in_offset=48):
    return code(
        0x27BDFFC0,  # addiu sp, sp, -64
        0x86060020,  # lh a2, 32(s0)
        0x24080001,  # addiu t0, zero, 1
        0x95270008,  # lhu a3, 8(t1)
        0xAFA80000 | stack_slot,  # sw t0, slot(sp)
        0x27A40028,  # addiu a0, sp, 40
        jal(WRAPPER),
        0x27A50000 | in_offset,  # addiu a1, sp, offset (delay slot)
    )


def test_split_double_wrapper_checks_both_sides_of_call():
    callee = {'name': 'compute', 'vram': CALLEE, 'status': 'matched',
              'target': code(0x00C04021, 0x00E04821)}
    definition = {'name': 'compute', 'matched_source': 'f64 compute(f64 x, s32 y, s32 z) { return x + y + z; }'}
    callers = {0x80001000: caller_target(), 0x80002000: caller_target()}
    out_pair = [0xE5C10000, 0xE5C00004]
    before_call = [0x27BDFFE8, 0xAFBF0014, 0xAFA40018, 0xC4AC0004, 0xC4AD0000]

    def wrapper_target():
        return code(*before_call, jal(CALLEE), 0, 0x8FAE0018, 0, *out_pair,
                    0x8FBF0014, 0x27BD0018, 0x03E00008, 0)

    class Net:
        def project_store(self, project):
            assert project == 1
            return self

        def all(self, sql, project, key):
            if key == 'compute':
                return [callee]
            return [{'target': callers[key], 'vram': key}]

        def xrefs(self, proj, fn):
            return {'called_by': {WRAPPER: list(callers)}}

    def fact():
        fn = {'name': 'wrapper', 'n_insns': 15, 'vram': WRAPPER, 'target': wrapper_target()}
        return '\n'.join(split_double_wrapper.evidence(
            Net(), {'id': 1, 'big_endian': True}, fn, SOURCE, [definition],
        ))

    callees = fact()
    assert callees
    result = dict(capture_followup_repairs.variants(SOURCE, 'wrapper', callees=callees))[split_double_wrapper.FAMILY]
    assert 'f64 compute(f64, s32, s32);' in result
    assert 'void wrapper(f64 *out, f64 *in, s32 index, s32 scale, s32 limit)' in result
    assert '*out = compute(*in, index, scale);' in result
    assert dict(capture_followup_repairs.variants(
        SOURCE, 'wrapper', header='#define UNRELATED 1\n', callees=callees,
    ))[split_double_wrapper.FAMILY] == result
    assert not split_double_wrapper.variants(SOURCE, 'wrapper', 'f32 compute(f32, f32);', callees)
    assert not split_double_wrapper.variants(SOURCE.replace('dst->low', 'dst->high'), 'wrapper', '', callees)
    assert not split_double_wrapper.variants(SOURCE, 'wrapper', '', '')

    callers[0x80002000] = caller_target(stack_slot=20)
    assert not fact()
    callers[0x80002000] = caller_target(in_offset=40)
    assert not fact()
    callers[0x80002000] = caller_target()
    callers[0x80003000] = code(0x00A02025, jal(WRAPPER), 0xAFA90010)  # fifth word in the delay slot
    assert fact()
    callers[0x80003000] = code(0x00A02025, jal(WRAPPER), 0xAFA90018)
    assert not fact()
    del callers[0x80003000]
    del callers[0x80002000]
    assert not fact()
    callers[0x80002000] = caller_target()
    original = out_pair.pop()
    out_pair.append(0)
    assert not fact()
    out_pair[-1] = original
    callee['target'] = code(0x24060000, 0x00E04821)  # overwrites a2 before reading it
    assert not fact()
