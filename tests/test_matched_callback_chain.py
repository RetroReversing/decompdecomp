import json
import struct
from types import SimpleNamespace

from decompnet.app import matched_callback_chain

_SOURCE = '''
#define M2C_FIELD(e,t,o) (*(t)((s8 *)(e) + (o)))
extern void *state;
void next(void);
void update(void) {
    u8 *p;
    p = (u8 *) state;
    p += 0x120;
    if ((ready()) == 0) {
        return;
    }
    *(short *) ((char *) p + 0x6) = 23;
    *(signed char *) ((char *) (*(int *) ((char *) &state + 0x0)) + 0x85) = 23;
    M2C_FIELD(state, s32 *, 0) = &next;
}
'''


def test_matched_callback_chain_composes_linked_donor_with_existing_rule(monkeypatch):
    owner, pred, callback, caller = 0x80004000, 0x80005000, 0x80006100, 0x80006000
    words = [
        0x3C038000, 0x8C634000, 0x27BDFFE0, 0xAFBF0014, 0x24630120,
        0x0C000000 | ((pred >> 2) & 0x03FFFFFF), 0xAFA3001C, 0x8FA3001C,
        0x3C048000, 0x10400009, 0x24844000, 0x240F0017, 0xA46F0006,
        0x8C980000, 0x3C198000, 0xA30F0085, 0x8C880000, 0x27396100,
        0xAD190000, 0x8FBF0014, 0x27BD0020, 0x03E00008, 0,
    ]
    fn = {'name': 'update', 'vram': caller, 'rom_offset': 0x1000, 'target': struct.pack('>23I', *words),
          'relocs': json.dumps([[20, 4, pred]])}
    predicate = {'name': 'ready', 'vram': pred, 'status': 'matched',
                 'matched_source': 's32 ready(void) { return 1; }'}
    declaration = 'typedef struct { void (*next_step)(void); u8 p[0x81]; u8 tick; u8 q[0x9A]; s16 slots[4]; } S;'
    donor_source = declaration + '\nextern S *state;\nvoid next(void) { state->tick = 0; }'
    donor = {'name': 'next', 'vram': callback, 'rom_offset': 0x1100, 'status': 'matched',
             'matched_source': donor_source}

    class Store:
        def all(self, *args):
            return [predicate, donor]

    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve={'state': owner}.get))
    console = SimpleNamespace(big_endian=True)

    def evidence(source=_SOURCE):
        return '\n'.join(matched_callback_chain.evidence(net, Store(), {'id': 1}, console, fn, source))

    def unsigned(module, **context):
        assert module == 'rule:clamped_count_chained_unsigned_halfword'
        assert 'state->tick = details[3] = 23;' in context['source']
        return [('clamped_count_chained_unsigned_halfword',
                 context['source'].replace('details[3]', '((u16 *)details)[3]'))]

    monkeypatch.setattr(matched_callback_chain.library_registry, 'run_rule', unsigned)
    facts = evidence()
    children = matched_callback_chain.variants(_SOURCE, 'update', callees=facts, asm='target')
    assert len(children) == 1
    text = children[0][1]
    assert 's16 *details = state->slots;' in text
    assert 'state->tick = ((u16 *)details)[3] = 23;' in text
    assert 'state->next_step = next;' in text
    assert text.index('if (ready() == 0)') < text.index('state->tick')
    assert not matched_callback_chain.variants(_SOURCE, 'update', 'extern void *state;', facts, 'target')
    assert not matched_callback_chain.variants(_SOURCE.replace('23', '24'), 'update', callees=facts, asm='target')
    assert matched_callback_chain.without_facts(facts) == ''
    assert not evidence(_SOURCE.replace('#define M2C_FIELD(e,t,o)', '#define OTHER(e,t,o)'))
    assert not evidence(_SOURCE.replace('extern void *state;', 'extern void *volatile state;'))

    fn['relocs'] = json.dumps([[20, 4, pred + 4]])
    assert not evidence()
    fn['relocs'] = json.dumps([[20, 4, pred]])
    fn['target'] = struct.pack('>23I', *words[:15], 0xA30E0085, *words[16:])
    assert not evidence()
    fn['target'] = struct.pack('>23I', *words)
    donor['rom_offset'] = 0x2100
    assert not evidence()
    donor['rom_offset'] = 0x1100
    donor['matched_source'] = donor_source.replace('slots[4]', 'slots[3]')
    assert not evidence()
    donor['matched_source'] = donor_source.replace('extern S *state;', 'extern S *different;')
    assert not evidence()
    donor['matched_source'] = donor_source
    predicate['matched_source'] = 's32 ready(s32 p) { return p; }'
    assert not evidence()
