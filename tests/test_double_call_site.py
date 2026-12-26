import struct
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, double_call_site

SOURCE = """extern u8 *owner;
s16 search(void *, s32, s32, s32, f64);
void prepare(u8 *);
void finish(void);

void run(void) {
    u8 *record;
    s32 unused;
    record = *(u8 **)(owner + 0x20);
    prepare(record);
    *(s16 *)(record + 0x58) = search(owner + 0x12, unused, *(s32 *)(record + 0x10), *(s32 *)(record + 0x14), *(f64 *)(record + 0x28));
    finish();
}
"""
ASSEMBLY = """lui $v0, %hi(owner)
lw $v0, %lo(owner)($v0)
lw $s2, 0x20($v0)
jal prepare
or $a0, $s2, $zero
lui $a0, %hi(owner)
lw $a0, %lo(owner)($a0)
lwc1 $ft3f, 0x28($s2)
lwc1 $ft3, 0x2C($s2)
lw $a2, 0x10($s2)
lw $a3, 0x14($s2)
addiu $a0, $a0, 0x12
swc1 $ft3f, 0x10($sp)
jal search
swc1 $ft3, 0x14($sp)
sh $v0, 0x58($s2)
"""


def test_double_call_site_requires_linked_abi_and_matching_layout():
    callee, helper, donor = 0x80002000, 0x80003000, 0x80004000
    records = [
        {'name': 'search', 'vram': callee,
         'target': struct.pack('>6I', 0x3C021111, 0x8C422222, 0x44876000, 0x44866800, 0xAFA40000, 0x00802825),
         'asm': 'lwc1 $ft4f, 0x10($sp)\nlwc1 $ft4, 0x14($sp)\nsub.d $ft2, $ft1, $ft4'},
        {'name': 'prepare', 'vram': helper},
    ]
    match = {'name': 'search', 'matched_source': 's16 search(s16 *p, f64 x, f64 y) { return 0; }'}
    typed = {'name': 'write_record', 'status': 'matched', 'matched_source':
             'void write_record(u8 *obj) { M2C_FIELD(obj, f64 *, 0x10) = 1.0; M2C_FIELD(obj, f64 *, 0x28) = 0.0; }'}
    project = {'id': 1, 'big_endian': True}

    class Net:
        def project_store(self, _):
            return self

        def all(self, sql, *args):
            if args == (1, 'search', 'prepare'):
                return records
            assert args == (1, donor)
            return [typed]

        def structs(self, *_):
            return SimpleNamespace(
                type_of=lambda term: 0 if term in {('arg', helper, 0), ('arg', donor, 0)} else None,
                layout=lambda _: SimpleNamespace(fields=[SimpleNamespace(offset=k, functions={donor}) for k in (16, 40)]),
            )

    def repair(source=SOURCE, asm=ASSEMBLY, callee_target=callee):
        target = struct.pack('>2I', *(0x0C000000 | ((address >> 2) & 0x03FFFFFF) for address in (helper, callee_target)))
        fn = {'name': 'run', 'vram': 0x80001000, 'target': target, 'n_insns': 32, 'asm': asm}
        evidence = '\n'.join(double_call_site.evidence(Net(), project, fn, source, [match]))
        return dict(capture_followup_repairs.variants(source, 'run', callees=evidence)).get(double_call_site.FAMILY)

    child = repair()
    assert 's16 search(s16 *, f64, f64);' in child
    assert 'search((s16 *)(owner + 0x12), *(f64 *)(record + 0x10), *(f64 *)(record + 0x28));' in child
    assert 'finish();' in child
    assert 'unused' not in child

    assert repair(asm=ASSEMBLY.replace('lw $a2', 'or $a1, $t4, $zero\nlw $a2')) is None
    assert repair(asm=ASSEMBLY.replace('0x14($sp)', '0x18($sp)')) is None
    assert repair(callee_target=helper) is None
    assert repair(SOURCE.replace('record + 0x14', 'record + 0x18')) is None
    assert repair(SOURCE.replace('    finish();', '    finish(unused);')) is None
    match['matched_source'] = 's16 search(s16 *p, s32 x, s32 y) { return 0; }'
    assert repair() is None
    match['matched_source'] = 's16 search(s16 *p, f64 x, f64 y) { return 0; }'
    typed['matched_source'] = typed['matched_source'].replace('0x10', '0x14')
    assert repair() is None
