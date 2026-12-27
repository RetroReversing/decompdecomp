import json
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_pool_ring_progress
from decompnet.app.callback_symbol_evidence import _word
from decompnet.rom.match import R_MIPS_HI16, R_MIPS_LO16
from decompnet.rom.symbols import Symbol, SymbolTable

_SLOT = '*(int *) ((char *) &tail + 0x0)'
_SOURCE = '''extern u8 objects[];
extern u8 pointers[];
extern void **tail;

void fill(void) {
    u8 *cursor;
    s32 index;

    tail = (void **) pointers;
    cursor = objects;
    index = 0;
    do {
''' + (f'        *tail = cursor;\n        {_SLOT} = ({_SLOT}) + 4;\n' * 4) + '''    } while (index != 8);
    objects[1] = 0;
}
'''


def test_linked_pool_ring_progress_preserves_bounded_cursor_and_linkage():
    pool, ring, tail = 0x80004000, 0x80004100, 0x80004200
    symbols = SymbolTable([
        Symbol('objects', pool, 96, 'bss'), Symbol('objects_rest', pool + 96, 32, 'bss'),
        Symbol('pointers', ring, 32, 'bss'), Symbol('tail', tail, 4, 'bss'),
    ])
    registers = [4, 5, 6]
    addresses = [tail, ring, pool]
    cursor, index, limit = 2, 3, 7
    words = [_word(15, 0, reg, address >> 16) for reg, address in zip(registers, addresses)]
    words.extend(_word(9, reg, reg, address) for reg, address in reversed(list(zip(registers, addresses))))
    words.extend((_word(43, 4, 5, 0), (6 << 21) | (cursor << 11) | 0x25, (index << 11) | 0x25,
                  _word(9, 0, limit, 8), _word(35, 4, 8, 0), _word(9, index, index, 4), _word(43, 8, cursor, 0)))
    for row in range(4):
        words.extend((_word(35, 4, 8, 0), _word(9, cursor, cursor, 16), _word(9, 8, 9, 4)))
        if row == 3:
            words.extend((_word(5, index, limit, -22), _word(43, 4, 9, 0)))
        else:
            words.extend((_word(43, 4, 9, 0), _word(43, 9, cursor, 0)))
    words.extend((0x03E00008, 0))
    relocs = [(4 * i, R_MIPS_HI16, addr) for i, addr in enumerate(addresses)]
    relocs.extend((4 * (5 - i), R_MIPS_LO16, addr) for i, addr in enumerate(addresses))

    def evidence(code=words, relocations=relocs, source=_SOURCE):
        fn = {'name': 'fill', 'vram': 0x80000800, 'target': b''.join(word.to_bytes(4, 'big') for word in code),
              'relocs': json.dumps(relocations)}
        return linked_pool_ring_progress.evidence(SimpleNamespace(symbols=lambda _: symbols), {'id': 1},
                                                 SimpleNamespace(big_endian=True), fn, source)

    facts = '\n'.join(evidence())
    [(family, child)] = capture_followup_repairs.variants(_SOURCE, 'fill', callees=facts)
    assert family == linked_pool_ring_progress.FAMILY
    assert 'for (index = 0; index < 8; index++)' in child
    assert '*tail++ = cursor;\n        cursor += 0x10;' in child
    assert 'objects[1] = 0;' in child
    assert not linked_pool_ring_progress.without_facts(facts)
    assert not linked_pool_ring_progress.variants(_SOURCE.replace('void fill', '/* edit */ void fill'), 'fill',
                                                   callees=facts)
    assert not evidence(relocations=relocs[:-1])
    assert not evidence(words[:32] + [_word(43, 4, cursor, 0)] + words[33:])
    assert not evidence(source=_SOURCE.replace('index != 8', 'index != 12'))
    symbols.by_addr[pool + 96].size = 16
    assert not evidence()
