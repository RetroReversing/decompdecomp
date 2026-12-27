import json
import struct

from decompnet.app import callback_symbol_evidence, capture_followup_repairs
from decompnet.seeds import M2C_MACROS

SOURCE = M2C_MACROS + """
extern void *owner;
extern void *published;

void run(void) {
    void *local;
    M2C_FIELD(owner, s32 *, 0x20) = (s32) (M2C_FIELD(owner, s32 *, 0x20) - 1);
    if (M2C_FIELD(owner, s32 *, 0x20) < 0) {
        local = M2C_FIELD(M2C_FIELD(owner, void **, 0x8), void **, 0x10);
        published = local;
        M2C_FIELD(local, u8 *, 0x18) = (u8) (M2C_FIELD(local, u8 *, 0x18) | M2C_FIELD(owner, u16 *, 0x2));
        M2C_FIELD(owner, M2C_UNK **, 0) = &(*(M2C_UNK *) &published);
    }
}
"""
WORDS = [
    0x3C048011, 0x24840008, 0x8C820000, 0,
    0x8C4E0020, 0, 0x25CFFFFF, 0xAC4F0020,
    0x8C820000, 0, 0x8C580020, 0, 0x0701000E, 0,
    0x8C590008, 0x3C058012, 0x8F280010, 0x24A50010, 0xACA80000,
    0x944A0002, 0x91090018, 0x3C0C8003, 0x012A5825, 0xA10B0018,
    0x8C8D0000, 0x258C8000, 0xADAC0000, 0x03E00008, 0,
]
RELOCS = [
    [0, 5, 0x80110008], [4, 6, 0x80110008],
    [60, 5, 0x80120010], [68, 6, 0x80120010],
    [84, 5, 0x80028000], [100, 6, 0x80028000],
]


def test_callback_symbol_requires_unique_matched_code_and_linked_store():
    callback = {'name': 'next_step', 'status': 'matched', 'matched_source': 'void next_step(void) { }'}
    matches = [callback]

    class Net:
        def symbols(self, _):
            return self

        def resolve(self, name):
            return {'owner': 0x80110008, 'published': 0x80120010}.get(name)

        def project_store(self, _):
            return self

        def all(self, sql, *args):
            assert args == (1, 0x80028000)
            return matches

    def choices(source=SOURCE, words=WORDS, relocs=RELOCS):
        fn = {'name': 'run', 'n_insns': len(words), 'target': struct.pack(f'>{len(words)}I', *words),
              'relocs': json.dumps(relocs)}
        facts = '\n'.join(callback_symbol_evidence.evidence(Net(), {'id': 1, 'big_endian': True}, fn, source))
        return [child for family, child in capture_followup_repairs.variants(source, 'run', callees=facts)
                if family == callback_symbol_evidence.FAMILY]

    composed, simple = choices()
    assert 'extern void next_step(void);' in composed
    assert '*(void (**)(void))owner = next_step;' in composed
    assert 'M2C_FIELD(published, u8 *, 0x18) |=' in composed
    assert 'void *local;' in simple
    assert not choices(SOURCE.replace('0x18', '0x19'))
    assert not choices(words=[*WORDS[:22], 0x012A6025, *WORDS[23:]])  # OR clobbers callback register
    assert not choices(words=[*WORDS[:26], 0xADAC0004, *WORDS[27:]])  # different destination slot
    assert not choices(relocs=[*RELOCS[:-1], [100, 6, 0x80028004]])
    matches.append(callback.copy())  # another overlay at the same address
    assert not choices()
    matches.pop()
    callback['status'] = 'open'
    assert not choices()
    callback['status'] = 'matched'
    callback['matched_source'] = 's32 next_step(void) { return 1; }'
    assert not choices()
