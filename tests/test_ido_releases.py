"""IDO 5.3 told from 7.1 by the target's own code (app/ido_releases.py): each habit was measured as the same C under
both compilers, and over every function of real IDO games by the profile that matched it (only the right release)."""
import struct

from decompnet.app import ido_releases, profile_drafts, profile_probe

NEW = {'toolchain': 'ido-7.1', 'flags': ['-O2', '-mips2']}
NEW_CFG = {'compiler': NEW}
NCC_CFG = {'compiler': NEW, 'function_compilers': {'1': {'toolchain': 'ido-7.1-ncc'}}}


def code(*words):
    return struct.pack(f'>{len(words)}I', *words)


def i(op, rs, rt, imm):
    return op << 26 | rs << 21 | rt << 16 | (imm & 0xFFFF)


def r(rs, rt, rd, sa, fn):
    return rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn


# lw $at, 0($t6); addiu $t6, $t6, 0xc; sw $at, -0xc($t0)
RECORD = code(i(0x23, 14, 1, 0), i(9, 14, 14, 12), i(0x2B, 8, 1, -12))
# andi $t2, $s1, 0xff; slt $at, $t2, $t3; bnez $at, .-; move $s1, $t2
COUNTER = code(i(0xC, 17, 10, 0xFF), r(10, 11, 1, 0, 0x2A), i(5, 1, 0, -3), r(10, 0, 17, 0, 0x25))
# sll $t8, $s2, 16; sra $s2, $t8, 16
LOCAL = code(r(0, 18, 24, 16, 0), r(0, 24, 18, 16, 3))
# sll $v0, $v1, 16; sra $t8, $v0, 16; move $v0, $t8
RETURN = code(r(0, 3, 2, 16, 0), r(0, 2, 24, 16, 3), r(24, 0, 2, 0, 0x25))
# sll $t4, $a0, 3; addiu $a0, $t4, 0xbe
ARGUMENT = code(r(0, 4, 12, 3, 0), i(9, 12, 4, 0xBE))
# f((u16)(g() + 3)): addiu $a0, $v0, 3; andi $t8, $a0, 0xffff; jal f; move $a0, $t8
NARROWED_ARGUMENT = code(i(9, 2, 4, 3), i(12, 4, 24, 0xFFFF), 0x0C000100, r(24, 0, 4, 0, 0x25))
# sll $s2, $s2, 16; sra $s2, $s2, 16
IN_PLACE = code(r(0, 18, 18, 16, 0), r(0, 18, 18, 16, 3))


def test_each_habit_of_ido_53_is_read_from_the_target():
    for target in (RECORD, COUNTER, LOCAL, RETURN, ARGUMENT, NARROWED_ARGUMENT):
        assert ido_releases.release(target) == 'ido-5.3', target
        assert ido_releases.other_release(NEW, target) == {'toolchain': 'ido-5.3', 'flags': NEW['flags']}
    assert ido_releases.release(IN_PLACE) == 'ido-7.1'
    assert ido_releases.other_release({'toolchain': 'ido-5.3', 'flags': []}, IN_PLACE) == {'toolchain': 'ido-7.1', 'flags': []}


def test_an_argument_narrowed_in_place_or_copied_elsewhere_is_no_sign_of_53():
    assert ido_releases.release(code(i(9, 2, 4, 3), 0x0C000100, i(12, 4, 4, 0xFFFF))) is None
    assert ido_releases.release(code(i(12, 4, 24, 0xFFFF), 0x0C000100, r(24, 0, 5, 0, 0x25))) is None


def test_the_shifted_argument_is_read_with_a_call_between_its_two_halves():
    # sll $t4, $a0, 3; jal; addiu $a0, $t4, 0xbe (in the delay slot)
    assert ido_releases.release(code(r(0, 4, 12, 3, 0), i(3, 0, 0, 0x100), i(9, 12, 4, 0xBE))) == 'ido-5.3'


def test_nothing_is_said_without_a_sign():
    # lw $t6, 0($a0); sw $t6, 0($a1): a plain word copy
    plain = code(i(0x23, 4, 14, 0), i(0x2B, 5, 14, 0))
    assert ido_releases.release(plain) is None
    assert ido_releases.other_release(NEW, plain) is None
    assert ido_releases.other_release({'toolchain': 'gcc-2.7.2-kmc', 'flags': []}, RECORD) is None
    assert ido_releases.other_release({'toolchain': 'ido-5.3', 'flags': []}, RECORD) is None
    assert profile_probe.ido_release_hint('mips', NEW, plain) == ''


def test_the_brief_names_the_release():
    hint = profile_probe.ido_release_hint('mips', NEW, RECORD)
    assert 'ido-5.3' in hint and 'record copy' in hint
    assert profile_probe.ido_release_hint('ppc', NEW, RECORD) == ''


def test_ncc_and_its_53_back_end_are_offered_for_cxx_looking_code():
    # lh $a0, 0x18($v0); lw $t9, 0x1c($v0); addu $a0, $a0, $s0; jalr $t9
    virtual = code(i(0x21, 2, 4, 0x18), i(0x23, 2, 25, 0x1C), r(4, 16, 4, 0, 0x21), r(25, 0, 31, 0, 9))
    found = [p['toolchain'] for p, _ in ido_releases.candidates(NEW_CFG, NEW, virtual)]
    assert found == ['ido-7.1-ncc']
    # mtc1 $at, $f14; mul.s $f8, $f2, $f14: only in a game that already has NCC matches
    multiply = code(0x3C01437F, 0x44817000, 0x460E1202)
    assert ido_releases.candidates(NEW_CFG, NEW, multiply) == []
    assert [p['toolchain'] for p, _ in ido_releases.candidates(NCC_CFG, NEW, multiply)] == ['ido-7.1-ncc']
    both = [p['toolchain'] for p, _ in ido_releases.candidates(NCC_CFG, NEW, RECORD)]
    assert both == ['ido-5.3', 'ido-5.3-ncc']
    ncc = {'toolchain': 'ido-7.1-ncc', 'flags': []}
    assert ido_releases.other_release(ncc, RECORD)['toolchain'] == 'ido-5.3-ncc'


def test_the_drafts_pass_judges_the_signed_profile_first():
    signed = ido_releases.candidates(NEW_CFG, NEW, RECORD)
    plan = profile_drafts.plan('mips', NEW, [], RECORD, signed=signed)
    assert plan[0]['toolchain'] == 'ido-5.3'


def test_the_probe_plan_leads_with_the_signed_profile_and_climbs_under_it():
    facts = profile_probe.Facts(own=dict(NEW), words=list(struct.unpack('>3I', RECORD)), code=RECORD, default=NEW)

    class Console:
        def profile_probes(self, facts):
            return []

    planned = profile_probe.plan(Console(), facts)
    assert planned[0]['toolchain'] == 'ido-5.3' and planned[0]['lead']
    assert profile_probe.climb_keys(planned, []) == {profile_probe.key(planned[0])}
