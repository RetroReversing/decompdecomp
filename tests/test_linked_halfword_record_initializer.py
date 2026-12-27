import json
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_halfword_record_initializer
from decompnet.app.callback_symbol_evidence import _word
from decompnet.rom.match import R_MIPS_HI16, R_MIPS_LO16
from decompnet.rom.symbols import Symbol, SymbolTable

_SOURCE = '''extern M2C_UNK cursor_limit;
extern M2C_UNK record_base;

void setup(void) {
    s16 *row;
    row = (s16 *) &cursor_limit;
    do {
    } while (row != (s16 *) &record_base);
}
'''


def test_linked_record_initializer_requires_constant_stores_in_proven_bss():
    base = 0x80007000
    end = base + 20
    symbols = SymbolTable([
        Symbol('record_base', base, 10, 'bss'), Symbol('other_record', base + 10, 10, 'bss'),
        Symbol('cursor_limit', end, 2, 'bss'),
    ])
    words = [
        _word(15, 0, 8, base >> 16), _word(15, 0, 10, end >> 16),
        _word(9, 0, 9, 5), _word(9, 8, 8, base), _word(9, 10, 10, end),
        _word(9, 8, 8, 10), _word(41, 8, 9, -8),
        _word(5, 8, 10, -3), _word(41, 8, 0, -4),
        0x03E00008, 0,
    ]
    relocations = [(0, R_MIPS_HI16, base), (4, R_MIPS_HI16, end), (12, R_MIPS_LO16, base), (16, R_MIPS_LO16, end)]

    def evidence(code=words, relocs=relocations, source=_SOURCE):
        fn = {
            'vram': 0x80000800, 'name': 'setup', 'target': b''.join(word.to_bytes(4, 'big') for word in code),
            'relocs': json.dumps(relocs),
        }
        return linked_halfword_record_initializer.evidence(SimpleNamespace(symbols=lambda _: symbols), {'id': 1},
                                                           SimpleNamespace(big_endian=True), fn, source)

    facts = '\n'.join(evidence())
    [(family, child)] = capture_followup_repairs.variants(_SOURCE, 'setup', callees=facts)
    assert family == linked_halfword_record_initializer.FAMILY
    assert 's16 fields[5];' in child and 'record_base[2]' in child
    assert 'for (row = 0; row < 2; row++)' in child
    assert 'record_base[row].fields[1] = 5;\n        record_base[row].fields[3] = 0;' in child
    assert not linked_halfword_record_initializer.without_facts(facts)
    assert not linked_halfword_record_initializer.variants(_SOURCE, 'setup', 'extern s32 record_base;', facts)
    assert not linked_halfword_record_initializer.variants(_SOURCE.replace('row;', 'row; /* edit */'), 'setup',
                                                            callees=facts)
    # The same loop shape is insufficient with an unknown source register or wrong linkage.
    assert not evidence(words[:6] + [_word(41, 8, 4, -8)] + words[7:])
    assert not evidence(relocs=relocations[:-1])
    assert not evidence(source=_SOURCE.replace('do {', 'do { run();'))
    symbols.by_addr[base + 10].size = 8
    assert not evidence()
