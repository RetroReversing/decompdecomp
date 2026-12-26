"""Records passed and returned by value in drafts (app/by_value_records.py)."""
import re

from decompnet.app import by_value_records as bv
from decompnet.app.matched_types import Layouts

# Tint fade(Tint from, s32 step): `from` homed at 0xC($sp) and read by byte, the result copied through the hidden $a0
FADE = """glabel fade
addiu      $sp, $sp, -0x8
sw         $a1, 0xC($sp)
lbu        $t6, 0xC($sp)
lbu        $t7, 0xD($sp)
addu       $t6, $t6, $a2
sb         $t6, 0x4($sp)
sb         $t7, 0x5($sp)
addiu      $t8, $sp, 0x4
lwl        $at, 0x0($t8)
lwr        $at, 0x3($t8)
swl        $at, 0x0($a0)
swr        $at, 0x3($a0)
or         $v0, $a0, $zero
jr         $ra
addiu     $sp, $sp, 0x8
"""
PLAIN = 'void *fade(void *arg0, u8 arg1, s32 arg2) {\n    return arg0;\n}\n'


def test_a_byte_off_an_arguments_low_end_is_a_records():
    listing = bv.Listing(FADE)
    assert listing.record_words() == {1}
    offset, size, lines = listing.returned()
    assert (offset, size) == (4, 4) and len(lines) == 6
    # a scalar's own byte is the low end, which is the other end of the word on a little-endian console
    scalar = 'addiu $sp, $sp, -0x8\nsw $a1, 0xC($sp)\nlbu $t6, 0xF($sp)\n'
    assert not bv.Listing(scalar).record_words() and bv.Listing(scalar, big_endian=False).record_words() == {1}
    # a little-endian unaligned pair names the last byte first
    little = FADE.replace('lwl        $at, 0x0', 'lwl        $at, 0x3').replace('lwr        $at, 0x3', 'lwr        $at, 0x0').replace(
        'swl        $at, 0x0', 'swl        $at, 0x3').replace('swr        $at, 0x3', 'swr        $at, 0x0')
    assert bv.Listing(little, big_endian=False).returned()[:2] == (4, 4)
    # $a0 used for something else is an ordinary pointer
    assert bv.Listing(FADE.replace('lbu        $t7, 0xD($sp)', 'lbu        $t7, 0x8($a0)')).returned() is None


def test_a_results_address_kept_in_its_home_over_a_call():
    spilled = """glabel place
addiu      $sp, $sp, -0x28
sw         $a0, 0x28($sp)
jal        fill
addiu      $a0, $sp, 0x18
addiu      $t6, $sp, 0x18
lw         $v0, 0x28($sp)
lw         $at, 0x0($t6)
sw         $at, 0x0($v0)
lw         $t8, 0x4($t6)
sw         $t8, 0x4($v0)
jr         $ra
addiu     $sp, $sp, 0x28
"""
    assert bv.Listing(spilled).returned()[:2] == (0x18, 8)
    assert bv.Listing(spilled.replace('lw         $v0, 0x28($sp)', 'lw         $v1, 0x28($sp)').replace('($v0)', '($v1)')).returned() is None
    assert bv.Listing(spilled.replace('0x4($v0)', '0x8($v0)')).returned() is None  # a gap: no whole record


def test_m2c_reads_the_home_as_a_pointer_and_the_pointer_becomes_the_record():
    seen = []

    def generate(asm, context):
        seen.append((asm, context))
        return ('void fade(void *arg0, Rec_fade *arg1, s32 arg2) {\n    u8 sp4;\n    u8 sp5;\n\n    sp4 = arg1->m0 + arg2;\n'
                '    sp5 = arg1->m1;\n    *arg0 = M2C_UNALIGNED32(sp4);\n}\n')
    (family, source), = bv.candidates(FADE, 'fade', PLAIN, '', generate)
    asm, context = seen[0]
    assert family == bv.FAMILY and len(seen) == 1
    assert 'lw $k0, 0xc($sp)\nlbu $t7, 0x1($k0)' in asm and 'swl' in asm  # (m2c reads the copy)
    assert re.search(r'\} Rec_fade;', context) and '(void *arg0, Rec_fade *arg1, s32 arg2);' in context
    assert 'Rec_fade fade(Rec_fade arg1, s32 arg2) {' in source
    assert 'arg0' not in source and 'ret.m0 = arg1.m0 + arg2;' in source and 'ret.m1 = arg1.m1;' in source and source.rstrip().endswith('return ret;\n}')


def test_a_function_without_the_signs_runs_no_m2c():
    plain = 'glabel f\naddiu $sp, $sp, -0x8\nsw $a1, 0xC($sp)\nlw $t6, 0xC($sp)\n'
    assert bv.candidates(plain, 'f', PLAIN, '', lambda *_: 1 / 0) == []
    assert bv.marked('plan', plain) == 'plan' != bv.marked('plan', FADE)


def test_only_consoles_with_home_slots():
    assert bv.applies({'platform': 'n64'}) and bv.applies({'platform': 'ps'})
    assert not bv.applies({'platform': 'n64', bv.SETTING: False})
    assert not any(bv.applies({'platform': name}) for name in ('ps2', 'psp', 'gba'))


VEC = 'typedef struct { f64 a; f64 b; f64 c; } Vec;\ntypedef struct { f64 x; f64 y; f64 z; } Point;\n'


def layouts():
    return Layouts([line for line in ('typedef float f32;', 'typedef double f64;', 'typedef int s32;', *VEC.splitlines())])


def words(kind, names):
    return ', '.join(f'/* {kind}+0x{4 * k:x} */ {name}' for k, name in enumerate(names))


def test_a_record_handed_on_a_record_result_and_two_names_of_one_layout():
    own = [f'arg{n}' for n in range(2, 8)]
    draft = (VEC + 'void *scaled(void *out, Vec v, f32 by);\nf32 size(Point p);\n'
             + f"void *unit(void *arg0, {', '.join(f's32 {n}' for n in own)}) {{\n"
             + ''.join(f'    s32 sp{at:X};\n' for at in range(0x28, 0x58, 4)) + '\n'
             + f"    scaled(&sp40, {words('Vec', own)}, size({words('Point', own)}));\n"
             + ''.join(f'    sp{0x28 + k:X} = sp{0x40 + k:X};\n' for k in range(0, 24, 4))
             + ''.join(f'    M2C_FIELD(arg0, s32 *, {k:#x}) = sp{0x40 + k:X};\n' for k in range(0, 24, 4)) + '    return arg0;\n}\n')
    made = bv.joined(draft, 'unit', layouts(), ['scaled'])
    assert 'Vec unit(Vec arg2) {' in made and 'Vec scaled(Vec v, f32 by);' in made
    assert 'typedef Vec Point;' in made  # C takes two structs for two types, whatever they hold
    assert [line.strip() for line in made[made.index('unit(') :].splitlines() if '=' in line or 'return' in line] == [
        'sp40 = scaled(arg2, size(arg2));', 'sp28 = sp40;', 'return sp28;']


def test_words_of_a_frame_record_become_its_members():
    head = 'typedef struct { s32 left; f32 up; } Edge;\nvoid draw(Edge e);\n'
    known = Layouts(['typedef float f32;', 'typedef int s32;', head.splitlines()[0]])
    body = 'void f(void) {\n    s32 sp10;\n    f32 sp14;\n\n    sp10 = 1;\n    sp14 = 2.0f;\n    fill(&sp10);\n    draw(%s);\n}\n'
    made = bv.joined(head + body % words('Edge', ['sp10', 'sp14']), 'f', known)
    assert 'sp10.left = 1;' in made and 'sp10.up = 2.0f;' in made and 'fill(&sp10);' in made and 'draw(sp10);' in made
    assert made.count('Edge sp10;') == 1 and 's32 sp10;' not in made
    assert bv.joined(head + body % '/* Edge+0x0 */ sp10', 'f', known) is None  # half a record: left as it was
    assert bv.joined(head + body % 'sp10', 'f', known) is None
    assert bv.taken(head, known) and not bv.taken('void draw(Edge *e, s32 n);', known)
