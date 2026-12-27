import hashlib
import json

from decompnet.app import linked_halfword_views as repair
from decompnet.rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16


def test_linked_signed_view_requires_same_published_pointer():
    owner, lookup = 0x80016000, 0x80002200
    words = [
        0x3C088001, 0x25086000, 0, 0xAD090000, 0x85240024, 0xAFA7001C,
        (3 << 26) | ((lookup & 0x0FFFFFFF) >> 2), 0xAFA50018,
    ]
    relocations = [(0, R_MIPS_HI16, owner), (4, R_MIPS_LO16, owner), (24, R_MIPS_26, lookup)]

    def row(code, relocs=relocations):
        return dict(vram=0x80001000, target=b''.join(word.to_bytes(4, 'big') for word in code), relocs=json.dumps(relocs))

    assert repair._signed_argument(row(words), lookup, owner, 0x24)
    assert not repair._signed_argument(row(words), lookup, owner, 0x28)
    assert not repair._signed_argument(row(words, [(0, R_MIPS_HI16, owner), (24, R_MIPS_26, lookup)]), lookup, owner, 0x24)
    other_pointer = [*words[:3], 0xAD0A0000, *words[4:]]
    assert not repair._signed_argument(row(other_pointer), lookup, owner, 0x24)
    unsigned = [*words[:4], 0x95240024, *words[5:]]
    assert not repair._signed_argument(row(unsigned), lookup, owner, 0x24)


def test_linked_halfword_views_keep_all_other_source_uses():
    source = """typedef struct Scene {
    s16 selection;
} Scene;
extern Scene *selected;
void *lookup(s16);
void render();

void update(void) {
    void *group;
    group = lookup(selected->selection);
    render(((u16)~selected->selection) & 3);
    render(3);
}
"""
    digest = hashlib.sha256(source.encode()).hexdigest()
    fact = f'/* decompdecomp halfword views: {digest} */'
    [(family, child)] = repair.variants(source, 'update', fact)
    assert family == repair.FAMILY
    assert child == source.replace('s16 selection;', 'u16 selection;').replace(
        'lookup(selected->selection)', 'lookup((s16)selected->selection)',
    )
    assert repair.variants(source + '\n', 'update', fact) == []
    assert repair._site(source.replace('    render(3);', '    test(selected->selection);\n    render(3);'), 'update') is None
    assert repair._site(source.replace('void *lookup(s16);', 'void *lookup(s32);'), 'update') is None
