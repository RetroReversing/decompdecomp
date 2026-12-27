import json
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_halfword_bank_clear
from decompnet.app.callback_symbol_evidence import _word
from decompnet.rom.match import R_MIPS_HI16, R_MIPS_LO16
from decompnet.rom.symbols import Symbol, SymbolTable

_SOURCE = '''extern M2C_UNK bank_a;
extern M2C_UNK bank_end;
extern M2C_UNK bank_b;

void work(void) {
    M2C_UNK *cursor_a;
    M2C_UNK *cursor_b;

    cursor_a = &bank_end;
    cursor_b = &bank_a;
    rows: {
        cursor_a += 2;
        M2C_FIELD(cursor_b, s16 *, 2) = 0;
        M2C_FIELD(cursor_a, s16 *, -6) = 0;
        M2C_FIELD(cursor_b, s16 *, 4) = 0;
        M2C_FIELD(cursor_a, s16 *, -4) = 0;
        M2C_FIELD(cursor_b, s16 *, 6) = 0;
        M2C_FIELD(cursor_a, s16 *, -2) = 0;
        cursor_b += 8;
        M2C_FIELD(cursor_b, s16 *, -8) = 0;
        M2C_FIELD(cursor_a, s16 *, -8) = 0;
    }
    if (cursor_a != &bank_b) goto rows;
}
'''


def test_linked_halfword_bank_clear_checks_loop_operands_bounds_and_declarations():
    base_a, end, base_b = 0x80008000, 0x80008010, 0x80009000
    addr = [base_b, base_a, end]
    regs = [9, 8, 10]
    first, second, limit = 8, 9, 10
    addresses = SymbolTable([
        Symbol('bank_a', base_a, 14, 'bss'), Symbol('bank_a_tail', base_a + 14, 2, 'bss'),
        Symbol('bank_end', end, 2, 'bss'), Symbol('bank_b', base_b, 16, 'bss'),
    ])
    words = [_word(15, 0, reg, (address + 0x8000) >> 16) for reg, address in zip(regs, addr)]
    words.extend((0, 0))
    words.extend(_word(9, reg, reg, address) for reg, address in reversed(list(zip(regs, addr))))
    words.append(_word(9, first, first, 8))
    for offset in (2, 4, 6):
        words.extend((_word(41, second, 0, offset), _word(41, first, 0, offset - 8)))
    words.extend((_word(9, second, second, 8), _word(41, second, 0, -8), _word(5, first, limit, -10),
                  _word(41, first, 0, -8), 0x03E00008, 0))
    relocations = [(4 * i, R_MIPS_HI16, address) for i, address in enumerate(addr)]
    relocations.extend((4 * (7 - i), R_MIPS_LO16, address) for i, address in enumerate(addr))

    def evidence(code=words, relocs=relocations, source=_SOURCE):
        fn = {
            'vram': 0x80000800, 'name': 'work', 'target': b''.join(word.to_bytes(4, 'big') for word in code),
            'relocs': json.dumps(relocs),
        }
        return linked_halfword_bank_clear.evidence(SimpleNamespace(symbols=lambda _: addresses), {'id': 1},
                                                   SimpleNamespace(big_endian=True), fn, source)

    facts = '\n'.join(evidence())
    [(family, child)] = capture_followup_repairs.variants(_SOURCE, 'work', callees=facts)
    assert family == linked_halfword_bank_clear.FAMILY
    assert 'extern u16 bank_a[8];' in child and 'extern u16 bank_b[8];' in child
    assert 'bank_b[cursor_a] = 0;\n        bank_a[cursor_a] = 0;' in child
    assert 'goto rows' not in child and not linked_halfword_bank_clear.without_facts(facts)
    assert not linked_halfword_bank_clear.variants(_SOURCE, 'work', 'extern s32 bank_b;', facts)
    assert not linked_halfword_bank_clear.variants(_SOURCE.replace('void work', '/* edit */ void work'), 'work',
                                                   callees=facts)
    assert not evidence(relocs=relocations[:-1])
    assert not evidence(words[:18] + [_word(43, first, 0, -8)] + words[19:])
    assert not evidence(source=_SOURCE.replace('cursor_a += 2;', 'cursor_a += 4;'))
    addresses.by_addr[base_a + 14].kind = 'data'
    assert not evidence()
