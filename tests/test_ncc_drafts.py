"""IDO drafts under the C++ front end: the text made buildable (app/cpp_adapt.py) and the signs that call for it
(app/ido_releases.py)."""
import struct
from types import SimpleNamespace

from decompnet.app import cpp_adapt, ido_compat, ido_releases, profile_probe

NCC = 'ido-7.1-ncc'
DRAFT = '''void setSub(void *, unsigned short); /* matched callee */
M2C_UNK getMatrix();          /* extern */
extern s32 D_80000000;

void func_80001000(u8 *arg0) {
    s32 *p = NULL;
    char *s = "NULL";
    setSub(M2C_FIELD(arg0, s32 *, 0x14) + 0x78, 6U);
}
'''


def test_linkage_and_null_are_adapted_for_the_cpp_front_end_only():
    text = cpp_adapt.adapted(NCC, DRAFT)
    assert 'extern "C" void setSub(void *, unsigned short);' in text
    assert 'extern "C" M2C_UNK getMatrix(...);' in text
    assert 'extern "C" void func_80001000(u8 *arg0) {' in text
    assert 'extern s32 D_80000000;' in text
    assert 's32 *p = 0;' in text and '"NULL"' in text
    assert cpp_adapt.adapted('ido-7.1', DRAFT) == DRAFT
    assert ido_compat.adapted(NCC, DRAFT) == text
    already = 'extern "C" void f(void) { p = NULL; }'
    assert cpp_adapt.adapted(NCC, already) == 'extern "C" void f(void) { p = 0; }'


def test_records_defined_in_casts_are_named_at_the_top():
    source = 'void f(u8 *a) {\n    ((struct { f32 f; } *)a)->f = ((struct { f32 f; } *)(a + 4))->f;\n}'
    out = cpp_adapt.adapted(NCC, source)
    assert out.startswith('typedef struct { f32 f; } CppRecord0;\n')
    assert '((CppRecord0 *)a)->f = ((CppRecord0 *)(a + 4))->f;' in out


def _error(source, number, at, message):
    line = source.split('\n')[number - 1]
    column = line.index(at) - (len(line) - len(line.lstrip()))
    return (f'"func.cpp", line {number}: error(3252): {message}\n      {line.strip()}\n{" " * (6 + column)}^\n\n')


def test_casts_follow_the_front_ends_errors():
    source = 'void f(u8 *a) {\n    setSub(M2C_FIELD(a, s32 *, 0x14) + 0x78, 6U);\n    p = g(a, ")");\n}'
    log = (_error(source, 2, 'M2C_FIELD', 'argument of type "int" is incompatible with parameter of\n          type "void *"')
           + _error(source, 3, '= g', 'a value of type "void *" cannot be assigned to an entity of type "u8 *"'))
    out = cpp_adapt.casts(source, log)
    assert 'setSub((void *) (M2C_FIELD(a, s32 *, 0x14) + 0x78), 6U);' in out
    assert 'p = (u8 *) (g(a, ")"));' in out
    # no pointer on either side is a conversion C doesn't make by itself
    assert cpp_adapt.casts(source, _error(source, 2, 'M2C_FIELD', 'argument of type "float" is incompatible with '
                                                                  'parameter of type "int"')) == source


def test_judge_casts_and_compiles_again():
    source = 'void f(void) {\n    g(1 + 2);\n}'
    seen = []

    class Net:
        def _judge_with(self, proj, fn, toolchain, flags, text):
            seen.append(text)
            if '(void *)' in text:
                return False, SimpleNamespace(score=5), ''
            return False, None, _error(text, 2, '1 + 2', 'argument of type "int" is incompatible with parameter of '
                                                         'type "void *"')

    exact, diff, _, built = cpp_adapt.judge(Net(), None, None, NCC, [], source)
    assert not exact and diff.score == 5 and 'g((void *) (1 + 2));' in built and len(seen) == 2
    assert cpp_adapt.adapted(NCC, source) == built  # a later step builds the text that compiled


def _li(k):
    return 0x24010000 | (k & 0xFFFF)


def _beq_at(rs):
    return 0x10000000 | (rs << 21) | (1 << 16) | 4


def _code(words):
    return struct.pack(f'>{len(words)}I', *words)


OWN = {'toolchain': 'ido-7.1', 'flags': ['-O2', '-mips2']}


def test_an_unsorted_beq_chain_is_a_cpp_sign_and_a_sorted_one_is_not():
    def chain(*values):
        words = []
        for k in values:
            words += [_li(k), _beq_at(2)]
        return words + [0, 0x10000006, 0]

    assert ido_releases.source_order_switch(chain(8, 4, 2))
    assert not ido_releases.source_order_switch(chain(2, 4, 8))
    assert not ido_releases.source_order_switch(chain(8, 4))
    assert ido_releases.cxx_profile(OWN, _code(chain(8, 4, 2)), False)['toolchain'] == NCC


def test_a_virtual_call_with_its_delta_in_a_temporary():
    # lh $t0, 0x60($s0); lw $t9, 0x64($s0); jalr $t9
    assert ido_releases.virtual_call([0x86080060, 0x8E190064, 0x0320F809, 0x01122021])


VIRTUAL_CALL = [0x86080060, 0x8E190064, 0x0320F809, 0x01122021]
FOUR_CASES = [0x2F010004, 0x10200010, 0x0018C080, 0x3C018001, 0x00380821, 0x8C380010, 0x03000008, 0]  # sltiu $at, $t8, 4 .. jr $t8


def test_a_virtual_call_beside_a_four_entry_table_is_mipspros_cpp():
    both = _code(FOUR_CASES + VIRTUAL_CALL)
    found = ido_releases.candidates({}, OWN, both)
    assert [p['toolchain'] for p, _ in found][:2] == ['mipspro-7.2.1-ido5.3-ncc', 'mipspro-7.2.1-ncc']
    assert all(p['flags'] == OWN['flags'] for p, _ in found[:2])
    assert ido_releases.tabled_cxx({**OWN, 'toolchain': NCC}, both)  # IDO's own C++ front end tables from five cases too
    # neither sign alone, not five cases, not another compiler's function
    five = [0x2F010005, *FOUR_CASES[1:]]
    for words in (FOUR_CASES, VIRTUAL_CALL, five + VIRTUAL_CALL):
        assert ido_releases.tabled_cxx(OWN, _code(words)) == []
    assert ido_releases.tabled_cxx({'toolchain': 'gcc-2.7.2-kmc', 'flags': []}, both) == []
    assert ido_releases.tabled_cxx({'toolchain': 'mipspro-7.2.1-ncc', 'flags': []}, both) == []
    hint = profile_probe.ido_release_hint('mips', OWN, both)
    assert 'C++' in hint and 'mipspro-7.2.1-ido5.3-ncc' in hint


def test_signs_that_need_the_draft_probe_the_cpp_profile_and_its_children():
    two = [0x3C014000, 0x4481C000, 0x4618A502]  # lui $at, 0x4000; mtc1 $at, $f24; mul.s $f20, $f20, $f24
    spilled = [0x24840080, 0xAFA4006C]  # addiu $a0, $a0, 0x80; sw $a0, 0x6C($sp)
    assert ido_releases.draft_cxx_why(OWN, _code(two), [], 'x = 2.0f * i;')
    assert not ido_releases.draft_cxx_why(OWN, _code(two), [], 'x = i + i;')
    rows = [('|', 'addiu $a0, $a0, 0x80', 'addiu $s6, $a0, 0x80')]
    assert ido_releases.draft_cxx_why(OWN, _code(spilled), rows, '')
    assert not ido_releases.draft_cxx_why(OWN, _code(spilled), [], '')
    facts = profile_probe.Facts(own=OWN, code=_code(spilled), rows=rows, default=OWN)
    [probe] = profile_probe.target_signs(facts)
    assert probe['toolchain'] == NCC and probe['flags'] == OWN['flags'] and probe['lead'] and probe['children']
