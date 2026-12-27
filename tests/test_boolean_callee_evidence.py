import struct

from decompnet.app import boolean_callee_evidence, capture_followup_repairs

SOURCE = """void classify(s32, s32);
void run(void) {
    classify(0x48E0, 0x48EF);
}
"""
ASSEMBLY = """andi $a0, $a0, 0xFFFF
andi $a1, $a1, 0xFFFF
beq $a0, $a1, .Lequal
nop
or $v0, $zero, $zero
jr $ra
nop
.Lequal:
jr $ra
addiu $v0, $zero, 0x1
"""
WORDS = [0x3084FFFF, 0x30A5FFFF, 0x10850004, 0, 0x00001025, 0x03E00008, 0, 0x03E00008, 0x24020001]


def test_ignored_callee_uses_corroborated_integer_signature():
    words = iter(enumerate(WORDS))
    listing = []
    for line in ASSEMBLY.splitlines():
        if line.endswith(':'):
            listing.append(line)
        else:
            index, word = next(words)
            listing.append(f'/* {index * 4:04X} {0x80001234 + index * 4:08X} {word:08X} */ {line}')
    callee = {
        'name': 'classify', 'vram': 0x80001234, 'asm': '\n'.join(listing),
        'best_source': 's32 classify(u16 a, u16 b) { if (a == b) return 1; return 0; }',
        'target': struct.pack('>9I', *WORDS),
    }

    class Store:
        def all(self, query, *args):
            assert args[0] == 1
            return [callee]

    def markers(source=SOURCE, asm='jal classify', word=0x0C00048D):
        return '\n'.join(boolean_callee_evidence.evidence(
            Store(), 1, {'name': 'run', 'asm': asm, 'vram': 0x80002000, 'target': struct.pack('>I', word)},
            source, ['classify'],
        ))

    def repair(source=SOURCE, header='', facts=None):
        facts = markers(source) if facts is None else facts
        return dict(capture_followup_repairs.variants(source, 'run', header, facts)).get(boolean_callee_evidence.FAMILY)

    assert repair() == SOURCE.replace('void classify(s32, s32);', 's32 classify(u16, u16);')
    assert repair(facts='') is None
    assert repair(header='void classify(s32, s32);') is None
    assert repair(SOURCE.replace('0x48E0', '0x10000')) is None
    assert repair(SOURCE.replace('classify(0x48E0', 'return classify(0x48E0')) is None
    assert not markers(asm='jal neighboring')
    assert not markers(word=0x0C00048E)
    callee['best_source'] = callee['best_source'].replace('s32 classify', 'void *classify')
    assert not markers()
    callee['best_source'] = callee['best_source'].replace('void *classify', 's32 classify')
    callee['target'] = struct.pack('>9I', *WORDS[:-1], 0x24020002)
    assert not markers()
    callee['target'] = struct.pack('>9I', 0x30847FFF, *WORDS[1:])
    assert not markers()
