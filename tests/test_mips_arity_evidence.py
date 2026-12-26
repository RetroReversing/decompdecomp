import struct

import pytest

from decompnet.app import callee_arity_evidence, capture_followup_repairs
from decompnet.arch.mips_arity_evidence import unused_second_argument

NOP = 0
RETURN = 0x03E00008
CALL = 0x0C012345
WRITE_A1 = 0x24050001  # addiu a1, zero, 1
READ_A1 = 0x00A01025  # or v0, a1, zero
LOAD_A1 = 0x8C850000  # lw a1, 0(a0)
BRANCH = 0x10800002  # beq a0, zero, +2
LIKELY = 0x50800002  # beql a0, zero, +2


def code(*words):
    return struct.pack(f'>{len(words)}I', *words)


@pytest.mark.parametrize(('words', 'expected'), [
    ((RETURN, NOP), True),
    ((RETURN, READ_A1), False),
    ((BRANCH, WRITE_A1, NOP, READ_A1, RETURN, NOP), True),
    ((BRANCH, NOP, WRITE_A1, READ_A1, RETURN, NOP), False),
    ((LIKELY, WRITE_A1, READ_A1, RETURN, NOP), False),
    ((CALL, WRITE_A1, RETURN, NOP), True),
    ((CALL, NOP, RETURN, NOP), False),
    ((LOAD_A1, READ_A1, RETURN, NOP), False),
    ((0x8FA20004, RETURN, NOP), False),  # lw v0, 4(sp), incoming argument home
    ((0x0000000C, RETURN, NOP), False),  # syscall can consume a1 implicitly
    ((0x0080F809, WRITE_A1, RETURN, NOP), False),  # unresolved jalr a0
])
def test_unused_second_argument(words, expected):
    assert unused_second_argument(code(*words), big_endian=True) is expected


def test_callee_arity_trim_uses_only_proven_direct_callee():
    class Store:
        def all(self, _query, *args):
            assert args[0] == 1
            return [{'name': 'external', 'vram': 0x80001234, 'target': code(CALL, WRITE_A1, RETURN, NOP)}]

    evidence = '\n'.join(callee_arity_evidence.evidence(
        Store(), 1, True, {'asm': 'jal external'}, ['external'],
    ))
    assert evidence
    assert not callee_arity_evidence.evidence(Store(), 1, True, {'asm': 'jal other'}, ['external'])
    source = 's32 external(u8 *, s32);\ns32 run(u8 *ptr, s16 extra) { return external(ptr + 1, extra); }'
    expected = 's32 external(u8 *);\ns32 run(u8 *ptr, s16 extra) { return external(ptr + 1); }'

    def repairs(text, header='', callees=evidence):
        return [child for family, child in capture_followup_repairs.variants(text, 'run', header, callees)
                if family == callee_arity_evidence.FAMILY]

    assert repairs(source) == [expected]
    assert repairs(source, header='#define SOME_SYMBOL 7\n') == [expected]
    assert repairs(source, callees='') == []
    assert repairs(source, header='s32 external(u8 *, s32);') == []
    assert repairs(source.replace(', extra);', ', extra++);')) == []
    assert repairs(source.replace('external(u8 *,', 'external(f64,')) == []
    assert repairs(source.replace('s32 external', 'SomeStruct external')) == []
    assert repairs(source.replace('return external', 'external(ptr, 1); return external')) == []


def test_unused_second_argument_with_first_argument_home_and_restore():
    prologue = 0x27BDFFE0  # addiu sp, sp, -32
    restore = 0x27BD0020  # addiu sp, sp, 32
    save_first = 0xAFA40020  # sw a0, 32(sp)
    save_second = 0xAFA50024  # sw a1, 36(sp)
    assert unused_second_argument(code(prologue, save_first, restore, RETURN, NOP), True)
    assert not unused_second_argument(code(prologue, save_second, restore, RETURN, NOP), True)
    assert not unused_second_argument(code(prologue, save_first, restore, RETURN, 0x8FA20004), True)


def test_duplicate_word_locals_require_signed_halfword_target_evidence():
    class Store:
        def all(self, _query, *args):
            return [{'name': 'start', 'vram': 0x80001234, 'target': code(CALL, WRITE_A1, RETURN, NOP)}]

    assembly = """sll $a1, $v0, 16
sra $t0, $a1, 16
sll $a0, $t0, 16
sra $t1, $a0, 16
or $a0, $t1, $zero
or $a1, $t0, $zero
jal start
sw $t0, 0x20($sp)
lw $a1, 0x20($sp)
jal consume
addiu $a0, $zero, 0x1"""
    source = """void start(s16, s16);
void consume(s32, s32);

void run(u16 *ptr) {
    s32 index;
    s32 copy;
    index = *ptr - 1;
    copy = (s32)index;
    start(index, index);
    consume(1, copy);
}
"""

    def repair(text, asm):
        context = '\n'.join(callee_arity_evidence.evidence(Store(), 1, True, {'asm': asm}, ['start']))
        return dict(capture_followup_repairs.variants(text, 'run', callees=context)).get(callee_arity_evidence.FAMILY)

    result = repair(source, assembly)
    assert 'void start(s16);' in result
    assert 's32 copy;' not in result
    assert 'index = *ptr - 1;' in result
    assert 'start(index);\n    consume(1, (s16)index);' in result
    assert repair(source, assembly.replace('sra $t0', 'srl $t0')) is None
    assert repair(source, assembly.replace('lw $a1, 0x20', 'lw $a1, 0x24')) is None
    assert repair(source.replace('start(index, index)', 'start(index, index++)'), assembly) is None
    assert repair(source.replace('consume(1, copy);', 'consume(1, copy);\n    *ptr = index;'), assembly) is None


def test_callee_arity_trim_requires_transitive_proof_for_the_third_word():
    class Store:
        leaf_targets = [code(0x3C068001, 0x00C01025, RETURN, NOP)]  # lui a2, then read the replacement

        def all(self, query, *args):
            if 'vram=?' in query:
                assert args == (1, 0x80048D14)
                return [{'target': target} for target in self.leaf_targets]
            return [{'name': 'start', 'vram': 0x80001234, 'target': code(CALL, WRITE_A1, RETURN, NOP)}]

    assembly = """sll $a1, $v0, 16
sra $t0, $a1, 16
sll $a0, $t0, 16
sra $t1, $a0, 16
or $a0, $t1, $zero
or $a1, $t0, $zero
jal start
sw $t0, 0x20($sp)
lw $a1, 0x20($sp)
jal consume
addiu $a0, $zero, 0x1"""
    source = """void start(s16, s16, void **);
void consume(s32, s32);
extern u8 *global;

void run(u16 *ptr) {
    s32 index;
    index = (s16)(*ptr - 1);
    start(index, index, (void **)&global);
    consume(1, index);
}
"""
    store = Store()

    def repair(text):
        context = '\n'.join(callee_arity_evidence.evidence(store, 1, True, {'asm': assembly}, ['start'], text))
        return dict(capture_followup_repairs.variants(text, 'run', callees=context)).get(callee_arity_evidence.FAMILY)

    child = repair(source)
    assert 'void start(s16);' in child
    assert 'index = *ptr - 1;' in child
    assert 'start(index);\n    consume(1, (s16)index);' in child
    assert repair(source.replace('(void **)&global', '(void **)&global[index++]')) is None
    assert repair(source.replace('start(index, index', 'start(index, index++')) is None
    assert repair(source.replace('consume(s32, s32)', 'consume(s32, f64)')) is None
    assert repair(source.replace('consume(1, index);', 'consume(1, index);\n    *ptr = index;')) is None
    store.leaf_targets *= 2
    assert repair(source) is None
    store.leaf_targets = []
    assert repair(source) is None
    store.leaf_targets = [code(0x00C01025, RETURN, NOP)]  # directly consumes incoming a2
    assert repair(source) is None
    store.leaf_targets = [code(CALL, NOP, RETURN, NOP)]  # another unverified call
    assert repair(source) is None


def test_unused_nested_argument_may_still_be_live_after_return():
    from decompnet.arch.mips_arity_evidence import THIRD_ARG, unused_argument

    read_a2 = 0x00C01025
    target = code(CALL, NOP, read_a2, RETURN, NOP)
    assert not unused_argument(target, True, THIRD_ARG, vram=0x80001000, callee_unused=lambda _: True)
