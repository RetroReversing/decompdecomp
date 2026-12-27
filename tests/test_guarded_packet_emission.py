import json
import struct
from types import SimpleNamespace

from decompnet.app.capture_followup_repairs import variants
from decompnet.app.guarded_packet_emission import FAMILY, evidence


def test_packet_guard_needs_linked_skip_and_static_flag_clear():
    flag, cursor, packet, following = (0x80001000, 0x80002000, 0x80003000, 0x80004000)
    words = [
        0x3c058000, 0x24a52000,                 # cursor address in a1
        0x3c088000, 0x8d081000, 0x3c061234,     # load flag and form command
        0x1100000a, 0,                          # branch on zero to the next packet
        0x8ca30000, 0x3c098000, 0x25293000,     # load cursor and form packet address
        0x246a0008, 0xacaa0000,                 # cursor += 8
        0xac660000, 0xac690004,                 # write two packet words
        0x3c018000, 0xac201000,                 # clear the same flag
        0x8ca30000, 0x3c098000, 0x25294000,     # second packet begins at the join
        0x246a0008, 0xacaa0000, 0xac690004,
        0x03e00008, 0xac660000,                 # return and finish the second packet
    ]
    relocs = [[i * 4, kind, address] for i, kind, address in [
        (0, 5, cursor), (1, 6, cursor), (2, 5, flag), (3, 6, flag),
        (8, 5, packet), (9, 6, packet), (14, 5, flag), (15, 6, flag),
        (17, 5, following), (18, 6, following),
    ]]

    def target(code):
        return dict(name='publish', vram=0x80000100, relocs=json.dumps(relocs),
                    target=struct.pack(f'>{len(code)}I', *code))

    source = """\
typedef union { struct { unsigned int w0; unsigned int w1; } words; long long align; } Packet;
extern Packet *cursor;
extern int ready;
extern char first[], next[];
void publish(void) {
    {
        Packet *p = cursor++;
        p->words.w1 = (unsigned int) (&first);
        p->words.w0 = 0x12340000;
        ready = 0;
    }
    EMIT(cursor++, 0x12340000, &next);
}
"""
    asm = """\
    lui $t0, %hi(ready)
    lw $t0, %lo(ready)($t0)
    lui $a2, 0x1234
    beqz $t0, .Lnext
    nop
    lui $at, %hi(ready)
    sw $zero, %lo(ready)($at)
.Lnext:
    jr $ra
    nop
"""
    symbols = dict(ready=flag, cursor=cursor, first=packet, next=following)
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=symbols.get))
    console = SimpleNamespace(big_endian=True)
    proj = dict(id=1)
    facts = evidence(net, proj, console, target(words), source)
    assert len(facts) == 1
    (family, child), = variants(source, 'publish', callees=facts[0], asm=asm)
    assert family == FAMILY
    assert '= &ready;\n' in child
    assert 'if ((*__base_ready) != 0)' in child
    assert '(*__base_ready) = 0;' in child
    assert not variants(source + '\n', 'publish', callees=facts[0], asm=asm)

    wrong_edge = words.copy()
    wrong_edge[5] -= 1  # flag clear now runs on both paths
    assert not evidence(net, proj, console, target(wrong_edge), source)
    wrong_clear = words.copy()
    wrong_clear[15] += 4
    assert not evidence(net, proj, console, target(wrong_clear), source)
    wrong_pointer = words.copy()
    wrong_pointer[9] += 4
    assert not evidence(net, proj, console, target(wrong_pointer), source)
