import json
from types import SimpleNamespace

from decompnet.app import five_double_owner_call as repair
from decompnet.rom.match import R_MIPS_26

SOURCE = """extern f64 project_score(u8 *, f64, f64, f64, f64, f64);

void update(u8 *owner, f64 amount) {
    u8 *child;
    f64 target;
    f64 value;
    f64 left;
    f64 right;

    child = *(u8 **)(owner + 0x8);
    target = project_score(owner, amount, *(f32 *)(child + 0xC), *(f32 *)(child + 12), *(f64 *)(owner + 0x70), *(f64 *)(owner + 0x78));
    value = *(f64 *)(owner + 0xA0);
    if ((value < 0.0 ? -value : value) < 1.0) {
        *(f64 *)(owner + 0xA0) = 0.0f;
    }
    left = *(f64 *)(owner + 0xB0) * value;
    right = *(f64 *)(owner + 0xB8) * value;
}
"""
ABI = """lw $v1, 0x8($a0)
mtc1 $a3, $fa0
lwc1 $ft0, 0xC($v1)
lwc1 $ft1, 0x1C($v1)
cvt.d.s $ft3, $ft0
swc1 $ft3, 0x14($sp)
swc1 $ft3f, 0x10($sp)
lwc1 $ft4, 0x74($a0)
lwc1 $ft4f, 0x70($a0)
swc1 $ft4, 0x1C($sp)
swc1 $ft4f, 0x18($sp)
cvt.d.s $fa1, $ft1
lwc1 $ft5, 0x7C($a0)
lwc1 $ft5f, 0x78($a0)
mtc1 $a2, $fa0f
sw $a0, 0x60($sp)
swc1 $ft5, 0x24($sp)
jal project_score
swc1 $ft5f, 0x20($sp)
lw $a0, 0x60($sp)
"""
CLAMP = """bc1f .Lproduct
nop
mtc1 $zero, $ft0f
mtc1 $zero, $ft0
swc1 $ft0f, 0xA0($a0)
swc1 $ft0, 0xA4($a0)
lwc1 $fv1, 0xA4($a0)
lwc1 $fv1f, 0xA0($a0)
nop
.Lproduct:
lwc1 $ft3f, 0xB0($a0)
lwc1 $ft3, 0xB4($a0)
lwc1 $ft4f, 0xB8($a0)
mul.d $fs0, $ft3, $fv1
lwc1 $ft4, 0xBC($a0)
nop
nop
nop
mul.d $fs1, $ft4, $fv1
"""


def test_five_double_owner_call_requires_current_link_and_distinct_fields():
    address = 0x80002000
    row = dict(name='project_score', vram=address,
               matched_source='f64 project_score(f64 a, f64 b, f64 c, f64 d, f64 e) { return a; }')
    word = (3 << 26) | ((address & 0x0FFFFFFF) >> 2)
    fn = dict(name='update', vram=0x80000000, asm=ABI + CLAMP, target=word.to_bytes(4, 'big'),
              relocs=json.dumps([(0, R_MIPS_26, address)]))
    store = SimpleNamespace(all=lambda *_args: [row])
    context = (store, {'id': 1}, SimpleNamespace(big_endian=True))

    fact, = repair.evidence(*context, fn, SOURCE)
    assert fact.endswith('0x1C clamp */')
    assert repair.without_facts(fact) == ''
    assert repair.variants(SOURCE + '\n', 'update', fact) == []
    [(family, corrected)] = repair.variants(SOURCE, 'update', fact)
    assert family == repair.FAMILY
    assert 'extern f64 project_score(f64, f64, f64, f64, f64);' in corrected
    assert 'project_score(amount, *(f32 *)(child + 0x1C), *(f32 *)(child + 0xC),' in corrected
    assert corrected.count('value = *(f64 *)(owner + 0xA0);') == 2

    assert repair.evidence(*context, {**fn, 'relocs': '[]'}, SOURCE) == []
    same_field = ABI.replace('0x1C($v1)', '0xC($v1)')
    assert repair.evidence(*context, {**fn, 'asm': same_field + CLAMP}, SOURCE) == []
    assert repair.evidence(*context, {**fn, 'asm': ABI + ABI}, SOURCE) == []
    row['matched_source'] = row['matched_source'].replace('f64 e', 's32 e')
    assert repair.evidence(*context, fn, SOURCE) == []


def test_five_double_owner_call_without_clamp_proof_preserves_local_reads():
    angle = repair._site(SOURCE, 'update')[-1]
    assert repair._clamp_seen(CLAMP, angle)
    assert not repair._clamp_seen(CLAMP.replace('lwc1 $fv1, 0xA4', 'lwc1 $fv0, 0xA4'), angle)
