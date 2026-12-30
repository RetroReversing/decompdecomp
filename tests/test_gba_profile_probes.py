"""An agbcc function whose instructions are all right is judged under GCC 2.96 without anyone asking."""
from collections import Counter
from dataclasses import replace

import pytest

from decompnet import consoles
from decompnet.app import profile_probe
from decompnet.consoles.gba import profile_probes

OWN = {'toolchain': 'agbcc', 'flags': ['-mthumb-interwork', '-O2']}
REGISTERS = [(' ', 'bx lr', 'bx lr'), ('r', 'ldr r3, [r3]', 'ldr r0, [r0]')]
ORDER = [*REGISTERS, ('o', 'movs r1, #0x80', ''), ('o', '', 'movs r1, #0x80')]
GCC_296 = {'toolchain': 'camelot-gcc', 'flags': ['-O2', '-mthumb', '-mthumb-interwork', '-mcpu=arm7tdmi']}


def facts(rows, score=15, own=OWN):
    return profile_probe.Facts(own=own, arch='arm', big_endian=False, rows=rows, score=score)


def planned(f):
    return profile_probe.plan(consoles.get('gba'), f)


@pytest.mark.parametrize('rows,score', [(REGISTERS, 15), (ORDER, 70), (ORDER, 305)])
def test_register_and_order_rows_are_judged_under_gcc_296_first(rows, score):
    first = planned(facts(rows, score))[0]
    assert profile_probe.key(first) == profile_probe.key(GCC_296)
    assert first['lead']


# a call's constants loaded in another order: the rows pair up as missing, changed and extra instructions
CONSTANTS = [(' ', 'push {lr}', 'push {lr}'), ('<', 'movs r0, #0x90', ''), ('i', 'movs r2, #0xb0', 'movs r0, #0x90'),
             (' ', 'lsls r0, r0, #4', 'lsls r0, r0, #4'), ('i', 'movs r1, #1', 'movs r2, #0xb0'), ('>', '', 'movs r1, #1')]


def test_order_that_pairs_up_as_changed_rows_is_still_order():
    found = planned(facts(CONSTANTS, 220))
    assert [(p['toolchain'], p['children']) for p in found if p.get('children')] == [('camelot-gcc', 16), ('gcc-3.0-gba', 16)]
    other = [*CONSTANTS[:-1], ('>', '', 'movs r1, #2')]
    assert not [p for p in planned(facts(other, 220)) if p['toolchain'] in ('camelot-gcc', 'gcc-3.0-gba')]


@pytest.mark.parametrize('marker', ['|', '<', '>', 'i'])
def test_a_different_instruction_is_not_another_register_order(marker):
    assert not [p for p in planned(facts([*ORDER, (marker, 'adds r0, #1', 'adds r0, #2')])) if p['toolchain'] == 'camelot-gcc']


def test_no_rows_no_gcc_296_and_a_near_miss_gets_the_other_agbcc():
    others = profile_probes.probes(facts([], 15))
    assert [(p['toolchain'], p['flags']) for p in others] == [('old_agbcc', ['-mthumb-interwork', '-O2']),
                                                             ('old_agbcc', ['-mthumb-interwork', '-O1'])]
    # (quick: judged as soon as a draft lands near, profile_probe.run_near_draft)
    near = profile_probe.near_draft_profiles(consoles.get('gba'), replace(facts(ORDER, 15), ready=lambda toolchain: True))
    assert [p['toolchain'] for p in near] == ['old_agbcc', 'old_agbcc']
    back = profile_probes.probes(facts([], 15, {'toolchain': 'old_agbcc', 'flags': '-O1 -fprologue-bugfix'}))
    assert [(p['toolchain'], p['flags']) for p in back] == [('agbcc', ['-O1']), ('agbcc', ['-O2'])]


def test_a_saved_best_far_from_exact_is_judged_under_old_agbcc_and_searched_there():
    """A saved best of 965 under agbcc -O2 was 250 under old_agbcc -O1: the score says nothing about which build it was."""
    found = [p for p in planned(facts([('|', 'adds r0, #1', 'adds r0, #2')], 965)) if p['family'] == 'sibling_agbcc']
    assert [p['flags'][-1] for p in found] == ['-O2', '-O1'] and not any(p['quick'] for p in found)
    assert {profile_probe.key(p) for p in found} <= profile_probe.climb_keys(found, [])


def test_other_compilers_and_custom_commands_are_left_alone():
    assert profile_probes.probes(facts(ORDER, own={'toolchain': 'agbcp', 'flags': ['-O2']})) == []
    assert profile_probes.probes(facts(ORDER, own=dict(OWN, cmd='custom'))) == []


def test_an_arm_functions_diff_is_read_for_the_probes(monkeypatch):
    from decompnet.app import profile_detection
    monkeypatch.setattr(profile_detection, 'saved_rows', lambda *a: ORDER)
    monkeypatch.setattr(profile_detection, 'neighbours', lambda *a: (profile_probe.Counter(), 0))

    class Net:
        def cfg(self, proj):
            return {'compiler': OWN}

        def _context(self, *a):
            return {'header': ''}

    fn = {'id': 1, 'name': 'sub_08000000', 'vram': 0x08000000, 'target': b'', 'unit': 1, 'best_score': 70, 'meta': None}
    found = profile_probe.gather(Net(), {'id': 1, 'arch': 'arm', 'big_endian': 0, 'slug': 's'}, fn, 'int x;')
    assert found.rows == ORDER and found.score == 70


def test_an_arm_function_is_judged_under_gcc_296_without_thumb():
    arm = {'toolchain': 'agbcc_arm', 'flags': ['-mthumb-interwork', '-O2']}
    wrong = facts([('|', 'mov r0, #1', 'mov r0, #2')], 1145, arm)
    assert profile_probes.probes(wrong) == []  # nothing points to 2.96
    flags = ['-O2', '-mthumb-interwork', '-mcpu=arm7tdmi']
    moved = Counter({profile_probe.key(GCC_296): 1})
    for f in (facts(ORDER, 70, arm), replace(wrong, default=GCC_296), replace(wrong, common=moved), replace(wrong, votes=moved)):
        found = profile_probes.probes(f)
        newer = [('gcc-3.0-gba', flags)] if profile_probes.only_registers_and_order(f.rows) else []
        assert [(p['toolchain'], p['flags']) for p in found] == [
            ('camelot-gcc', [*flags, '-freorder-blocks']), ('camelot-gcc', flags), *newer]
        assert profile_probe.key(found[0]) in [profile_probe.key(p) for p in planned(f)]


def test_a_texts_repair_children_are_judged_under_gcc_296_too(monkeypatch):
    """The draft lacked a call's argument: no closer under agbcc with it, worse under 2.96 without it."""
    from decompnet.app import deep_profiles, draft_repairs, repair_asm
    judged = []

    def probe(search, agent, proj, fn, source, profile, **_):
        judged.append((source, profile['toolchain']))
        return 0 if source == 'draft+arg' else 265

    monkeypatch.setattr(deep_profiles, 'probe', probe)
    monkeypatch.setattr(repair_asm, 'current', lambda net, proj, fn, text: fn['asm'])

    def variants(text, *a, labels, **k):
        out = [f'{text}+{i}' for i in range(20)] + [text + '+arg']
        labels.update({c: 'thumb_stored_argument' if c.endswith('arg') else 'other' for c in out})
        return out

    monkeypatch.setattr(draft_repairs, 'variants', variants)

    class Search:
        net, tested, limit = None, 0, 40

        def check(self):
            pass

    plan = planned(facts(REGISTERS))
    assert profile_probe.judge_children(Search(), None, {}, {'name': 'f'}, ('draft', None), facts(REGISTERS), plan)
    assert judged == [('draft+arg', 'camelot-gcc')]


def test_block_reordering_is_tried_from_agbcc_and_from_gcc_296_itself():
    reorder = ['-O2', '-mthumb', '-mthumb-interwork', '-freorder-blocks']
    assert reorder in [p['flags'] for p in planned(facts(ORDER, 270))]
    [own] = [p for p in profile_probes.probes(facts([], 270, GCC_296)) if p['family'] == 'gcc_296_reorder']
    assert (own['toolchain'], own['flags']) == ('camelot-gcc', [*GCC_296['flags'], '-freorder-blocks'])
    again = profile_probes.probes(facts([], 270, {'toolchain': 'camelot-gcc', 'flags': reorder}))
    assert {p['family'] for p in again} == {'gcc_296_passes', 'gcc_30', 'gcc_30_gcse'}
    # -O2's passes at -O1, keeping strict aliasing and not
    assert [[f for f in p['flags'] if 'strict' in f] for p in again if p['family'] == 'gcc_296_passes'] == [
        ['-fstrict-aliasing'], ['-fno-strict-aliasing']]


def test_code_after_the_epilogue_is_judged_reordered_at_o2_and_o1():
    import struct
    # push {r4, lr}; beq; pop {r4}; pop {r1}; bx r1; movs r0, #1; b (the first pop)
    code = struct.pack('<7H', 0xB510, 0xD002, 0xBC10, 0xBC02, 0x4708, 0x2001, 0xE7FB)
    plain = struct.pack('<4H', 0xB500, 0x2000, 0xBC02, 0x4708)
    assert profile_probes.code_after_epilogue(code) and not profile_probes.code_after_epilogue(plain)
    for own in (OWN, GCC_296):
        f = facts([('|', 'a', 'b')], 850, own)
        f.code = code
        levels = [next(x for x in p['flags'] if x.startswith('-O')) for p in planned(f)
                  if p['family'] == 'gcc_296_epilogue' and '-freorder-blocks' in p['flags']]
        assert levels == ['-O2', '-O1', '-O1', '-O1']
        # the last two are -O2's passes at -O1, whose branch cost leaves a short arm where it is
        assert [p['family'] for p in planned(f) if '-fschedule-insns2' in p['flags']] == ['gcc_296_epilogue'] * 2


def test_a_loop_step_after_the_epilogue_is_code_after_it():
    import struct
    # push {r4, lr}; LOOP: cmp r4, r5; bge END; cmp r0, r6; ble STEP; END: movs r0, r7; (8 more); pop {r4}; pop {r1};
    # bx r1; STEP: adds r4, #1; b LOOP. The branch goes far above the epilogue, not into it
    body = [0xB510, 0x42AC, 0xDA01, 0x42B0, 0xDD0B, 0x1C38, *[0x3001] * 8, 0xBC10, 0xBC02, 0x4708, 0x3401]
    at = 2 * len(body)
    step = 0xE000 | (((2 - (at + 4)) // 2) & 0x7FF)
    code = struct.pack(f'<{len(body) + 1}H', *body, step)
    assert profile_probes.code_after_epilogue(code)
    # a branch out of the bytes (a pool word that reads as one) is not the function's
    assert not profile_probes.code_after_epilogue(struct.pack('<4H', 0xB500, 0xBC02, 0x4708, 0xE700))


def test_a_target_that_saves_r8_and_not_r7_is_judged_with_registers_reserved():
    import struct
    # push {r4, r5, r6, lr}; mov r6, r8; push {r6}; adds r4, r0, #0
    skips = struct.pack('<4H', 0xB570, 0x4646, 0xB440, 0x1C04)
    saves_r7 = struct.pack('<4H', 0xB5F0, 0x4647, 0xB480, 0x1C04)
    assert profile_probes.unsaved_registers(skips) == ['-ffixed-r7', '-ffixed-r9', '-ffixed-r10']
    assert profile_probes.unsaved_registers(saves_r7) == []
    f = facts([('|', 'a', 'b')], 850, OWN)
    f.code = skips
    reserved = [[x for x in p['flags'] if x.startswith('-ffixed')] for p in planned(f) if p['family'] == 'reserved_registers']
    assert reserved == [['-ffixed-r7'], ['-ffixed-r7', '-ffixed-r9', '-ffixed-r10']]


def test_a_constant_set_after_the_stack_is_lowered_is_judged_without_prologue_scheduling():
    import struct
    # push {lr}; sub sp, #8; movs r3, #0; mov r8, r3; bx lr
    target = struct.pack('<5H', 0xB500, 0xB082, 0x2300, 0x4698, 0x4770)
    ours = struct.pack('<5H', 0xB500, 0x2300, 0xB082, 0x4698, 0x4770)
    assert profile_probes.zero_after_stack(target) and not profile_probes.zero_after_stack(ours)
    for code, flags in ((target, [[*GCC_296['flags'], '-mno-sched-prolog']]), (ours, [])):
        f = facts([('o', 'a', 'b')], 60, GCC_296)
        f.code = code
        assert [p['flags'] for p in planned(f) if p['family'] == 'gcc_296_prolog'] == flags


def test_a_loop_storing_through_base_and_stepped_offset_is_judged_without_strength_reduction():
    import struct
    # LOOP: adds r3, r0, r1; strh r6, [r1, r0]; strh r4, [r3, #2]; adds r1, #8; cmp r1, r2; ble LOOP
    indexed = struct.pack('<6H', 0x1843, 0x520E, 0x805C, 0x3108, 0x4291, 0xDDF9)
    # LOOP: strh r6, [r3]; adds r3, #8; cmp r3, r2; ble LOOP
    pointer = struct.pack('<4H', 0x801E, 0x3308, 0x4293, 0xDDFB)
    assert profile_probes.indexed_store_in_loop(indexed) and not profile_probes.indexed_store_in_loop(pointer)
    for code, flags in ((indexed, [[*GCC_296['flags'], '-fno-strength-reduce']]), (pointer, [])):
        f = facts([('|', 'a', 'b')], 60, GCC_296)
        f.code = code
        assert [p['flags'] for p in planned(f) if p['family'] == 'gcc_296_indexed'] == flags


GCC_30 = {'toolchain': 'gcc-3.0-gba', 'flags': ['-O2', '-mthumb', '-mthumb-interwork', '-mcpu=arm7tdmi']}


def test_a_function_set_to_gcc_296_is_judged_under_gcc_3_0_whatever_its_diff_says():
    found = [p for p in planned(facts([('|', 'a', 'b')], 28976, GCC_296)) if p['toolchain'] == 'gcc-3.0-gba']
    assert [p['flags'] for p in found] == [GCC_30['flags'], [*GCC_30['flags'], '-fno-gcse']]


def test_an_agbcc_function_is_judged_under_gcc_3_0_for_its_registers_or_a_game_that_uses_it():
    assert GCC_30['flags'] in [p['flags'] for p in planned(facts(ORDER, 70)) if p['toolchain'] == 'gcc-3.0-gba']
    wrong = facts([('|', 'a', 'b')], 850)
    assert not [p for p in planned(wrong) if p['toolchain'] == 'gcc-3.0-gba']
    used = replace(wrong, default=GCC_30)
    assert [p['flags'] for p in planned(used) if p['toolchain'] == 'gcc-3.0-gba'] == [GCC_30['flags']]


def test_a_gcc_3_0_function_is_judged_without_global_cse_once():
    [probe] = profile_probes.probes(facts([], 270, GCC_30))
    assert probe['flags'] == [*GCC_30['flags'], '-fno-gcse']
    assert profile_probes.probes(facts([], 270, {**GCC_30, 'flags': probe['flags']})) == []


def test_an_arm_function_that_ends_in_a_jump_is_judged_without_interwork():
    """GCC 3.0 with -mthumb-interwork jumps to a public function only when the same file already wrote it out."""
    import struct
    flags = ['-O2', '-mthumb-interwork', '-mcpu=arm7tdmi']
    own = {'toolchain': 'gcc-3.0-gba', 'flags': flags}
    leave = struct.pack('<4I', 0xE92D4010, 0xEB000100, 0xE8BD4010, 0xEA000100)  # push; bl; pop; b out of the function
    f = replace(facts([('|', 'b #0x40c', 'bx lr')], 1020, own), code=leave)
    first = profile_probes.probes(f)[0]
    assert (first['toolchain'], first['flags']) == ('gcc-3.0-gba', ['-O2', '-mcpu=arm7tdmi']) and first['lead']
    assert first['flags'] in [p['flags'] for p in planned(f)]
    # still set to agbcc_arm, in a game that builds with 3.0
    old = replace(f, own={'toolchain': 'agbcc_arm', 'flags': ['-mthumb-interwork', '-O2']}, default=own)
    assert ['-O2', '-mcpu=arm7tdmi'] in [p['flags'] for p in profile_probes.probes(old)]
    # a loop's `b` stays inside; `bx lr` is only written with interwork; without the flag there is nothing to take off
    inside = struct.pack('<3I', 0xE3A00001, 0xEAFFFFFD, 0xE1A0F00E)
    for code, profile in ((inside, own), (leave + struct.pack('<I', 0xE12FFF1E), own),
                          (leave, dict(own, flags=['-O2', '-mcpu=arm7tdmi'])), (leave, dict(own, flags=[*flags, '-mthumb']))):
        assert not [p for p in profile_probes.probes(replace(f, code=code, own=profile))
                    if p['family'] == 'gcc_30_sibling_call']


BASE = [(' ', 'push {r4, r5, lr}', 'push {r4, r5, lr}'), ('r', 'ldr r5, [r0, #4]', 'ldr r4, [r0, #4]'),
        ('>', '', 'adds r1, r4, r1'), ('i', 'ldrb r0, [r5, r1]', 'ldrb r0, [r1]')]


def test_a_loaded_base_indexed_in_one_access_is_judged_under_gcc_296_without_interwork():
    import struct
    def flags(rows, returns=0xBD30):
        f = replace(facts(rows, 465), code=struct.pack('<2H', 0xB530, returns))
        return [p['flags'] for p in planned(f) if p['family'] == 'gcc_296_base']
    assert flags(BASE) == [['-O1', '-mthumb'], ['-O2', '-mthumb']]
    assert flags(BASE, 0x4708) == [['-O1', '-mthumb', '-mthumb-interwork'], ['-O2', '-mthumb', '-mthumb-interwork']]
    store = [*BASE[:2], ('>', '', 'adds r1, r4, r1'), ('i', 'strh r2, [r5, r1]', 'strh r2, [r1]')]
    assert flags(store)
    pool = [BASE[0], ('i', 'ldr r5, [pc, #8]', 'ldr r4, [pc, #12]'), *BASE[2:]]
    moved = [*BASE[:2], ('r', 'adds r5, r5, r2', 'adds r4, r4, r2'), *BASE[2:]]
    signed = [*BASE[:3], ('i', 'ldrsb r0, [r5, r1]', 'ldrsb r0, [r1, r2]')]
    never_set = [*BASE[:3], ('i', 'ldrb r0, [r5, r6]', 'ldrb r0, [r1]')]
    both_index = [*BASE[:3], ('r', 'ldrb r0, [r5, r1]', 'ldrb r0, [r4, r1]')]
    for rows in (pool, moved, signed, never_set, both_index):
        assert flags(rows) == []
