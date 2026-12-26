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
