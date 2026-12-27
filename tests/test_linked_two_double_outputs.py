import hashlib
import json

from decompnet.app import linked_two_double_outputs as repair
from decompnet.rom.match import R_MIPS_26

SOURCE = """M2C_UNK project(f32, f32, f32 *, f32 *, M2C_UNK, f64, f64);
void update(void *state, f32 x, f32 y) {
    f32 sp48[2];
    f32 sp40[2];

    project(x, y, sp48, sp40, 0.0, (f64) x, (f64) y);
    if (M2C_BITWISE(f64, sp48[0]) < 0.0) {
        M2C_FIELD(state, f32 *, 0x20) = (f32) sp48[1];
    }
    if (M2C_BITWISE(f64, sp40[0]) > 0.0) {
        M2C_FIELD(state, f32 *, 0x24) = (f32) sp40[1];
    }
}
"""


def test_linked_double_outputs_change_only_the_recovered_contract():
    digest = hashlib.sha256(SOURCE.encode()).hexdigest()
    fact = f'/* decompdecomp two double outputs: {digest} */'
    [(family, child)] = repair.variants(SOURCE, 'update', fact)
    assert family == repair.FAMILY
    assert 'void project(f64 *, f64 *, f64, f64);' in child
    assert 'project(&sp48, &sp40, (f64) x, (f64) y);' in child
    assert 'f64 sp48;\n    f64 sp40;' in child
    assert 'if (sp48 < 0.0)' in child
    assert 'if (sp40 > 0.0)' in child
    assert repair.variants(SOURCE + '\n', 'update', fact) == []
    for extra in ('&sp48[1]', 'sp48[1] <<= 2', '++sp48[1]', 'sp48[0]'):
        altered = SOURCE.replace('    if (M2C_BITWISE', f'    consume({extra});\n    if (M2C_BITWISE', 1)
        assert repair._site(altered, 'update') is None


def test_linked_double_output_caller_requires_both_paired_reads():
    asm = """mtc1 $a1, $fa0
addiu $sp, $sp, -0x50
mtc1 $a2, $fa1
cvt.d.s $ft0, $fa0
sw $s0, 0x20($sp)
or $s0, $a0, $zero
sw $ra, 0x24($sp)
mfc1 $a3, $ft0
mfc1 $a2, $ft0f
cvt.d.s $ft1, $fa1
swc1 $ft1, 0x14($sp)
swc1 $ft1f, 0x10($sp)
addiu $a0, $sp, 0x48
jal project
addiu $a1, $sp, 0x40
lwc1 $ft2f, 0x48($sp)
lwc1 $ft2, 0x4C($sp)
lwc1 $ft3f, 0x40($sp)
lwc1 $ft3, 0x44($sp)
"""
    destination = 0x80002000
    call = (3 << 26) | ((destination & 0x0FFFFFFF) >> 2)
    fn = dict(asm=asm, vram=0x80001000, target=call.to_bytes(4, 'big'),
              relocs=json.dumps([(0, R_MIPS_26, destination)]))
    site = repair._site(SOURCE, 'update')[0]
    assert repair._caller(fn, destination, site)
    assert not repair._caller({**fn, 'asm': asm.replace('lwc1 $ft3, 0x44', 'lwc1 $ft2, 0x44')}, destination, site)
    assert not repair._caller({**fn, 'asm': asm.replace('addiu $a1, $sp, 0x40', 'addiu $a1, $sp, 0x48')}, destination, site)
