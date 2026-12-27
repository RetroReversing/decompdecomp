import json
import struct
from types import SimpleNamespace

from decompnet.app.capture_followup_repairs import variants
from decompnet.app.overlay_widening_copy import FAMILY, evidence


def test_widening_copy_requires_linked_unsigned_load_and_scoped_caller():
    pc, start = 0x80007000, 0x80008040
    # Three byte-to-halfword copies through a cursor advanced before the store.
    words = [
        0x3c098001, 0x25258040, 0x24a70006, 0x908c0000,
        0x24a50002, 0x00a7402b, 0x24840001, 0x1500fffb,
        0xa4acfffe, 0x03e00008, 0,
    ]
    caller_words = [
        0x27bdfff0, 0xafbd000c, 0xafa50004,    # frame and saved record pointer
        0x8faa0004, 0, 0x8d440008,             # load record, then its input field
        0x0c001c00, 0, 0x03e00008, 0,
    ]
    caller = dict(vram=pc - 0x100, rom_offset=0x900, relocs=json.dumps([[24, 4, pc]]),
                  target=struct.pack(f'>{len(caller_words)}I', *caller_words))

    def target(code):
        return dict(name='widen', vram=pc, rom_offset=0xa00, relocs='[]',
                    target=struct.pack(f'>{len(code)}I', *code))

    source = """\
extern M2C_UNK wrong;
extern M2C_UNK output;

void widen(void) {
    M2C_UNK *p;
    for (p = &wrong; ; ) {
        (s8 *)p += 0x2;
        M2C_FIELD(p, s16 *, -0x2) = 0;
        if ((u32) p >= (u32) &output) break;
    }
}
"""
    symbols = dict(wrong=0x80009000, output=start)
    net = SimpleNamespace(
        xrefs=lambda _, fn: {'called_by': {fn['vram']: {caller['vram']}}},
        project_store=lambda _: SimpleNamespace(all=lambda *args: [caller]),
        symbols=lambda _: SimpleNamespace(resolve=symbols.get),
    )
    proj = dict(id=1)
    console = SimpleNamespace(big_endian=True)
    facts = evidence(net, proj, console, target(words), source)
    assert len(facts) == 1
    (family, child), = variants(source, 'widen', callees=facts[0])
    assert family == FAMILY
    assert 'extern u16 output[3];' in child
    assert 'void widen(const u8 *source)' in child
    assert 'destination[-1] = character;' in child
    assert not variants(source + ' ', 'widen', callees=facts[0])
    assert not variants(source, 'widen', 'extern char output[];', callees=facts[0])

    signed_load = list(words)
    signed_load[3] = 0x808c0000
    assert not evidence(net, proj, console, target(signed_load), source)
    wrong_store = list(words)
    wrong_store[8] = 0xa4ac0000
    assert not evidence(net, proj, console, target(wrong_store), source)
    caller['rom_offset'] += 4
    assert not evidence(net, proj, console, target(words), source)
