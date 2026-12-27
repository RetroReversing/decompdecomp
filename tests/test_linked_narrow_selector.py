import hashlib
import json

from decompnet.app import linked_narrow_selector as repair
from decompnet.rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16


def test_linked_selector_needs_both_call_lanes_and_same_relocated_owner():
    owner, callee = 0x80014000, 0x80002000
    jal = (3 << 26) | ((callee & 0x0FFFFFFF) >> 2)
    indexed = [
        0x3C088001, 0x25084000, 0x8D090000, 0, 0x9524002A, 0,
        0x00805027, jal, 0x31440003, jal, 0x24040003,
    ]
    loads = [
        (0, R_MIPS_HI16, owner), (4, R_MIPS_LO16, owner), (28, R_MIPS_26, callee), (36, R_MIPS_26, callee),
    ]

    def row(words, relocs):
        return dict(vram=0x80001000, target=b''.join(word.to_bytes(4, 'big') for word in words), relocs=json.dumps(relocs))

    assert repair._linked_calls(row(indexed, loads), callee) == (owner, 0x2A)
    combined = [0, 0x3C088001, 0x8D094000, *indexed[3:]]
    combined_loads = [(4, R_MIPS_HI16, owner), (8, R_MIPS_LO16, owner), *loads[2:]]
    assert repair._linked_calls(row(combined, combined_loads), callee) == (owner, 0x2A)

    wrong_mask = [*indexed[:8], 0x31440007, *indexed[9:]]
    assert repair._linked_calls(row(wrong_mask, loads), callee) is None
    wrong_load = [*indexed[:4], 0x8524002A, *indexed[5:]]
    assert repair._linked_calls(row(wrong_load, loads), callee) is None
    assert repair._linked_calls(row(indexed, loads[:-1]), callee) is None


def test_linked_selector_composes_only_the_corroborated_prototype(monkeypatch):
    source = """typedef struct State {
    u16 selector;
} State;
extern State *model;
void show(s16);
void refresh(u8);

void update(void) {
    if (model->selector) {
        show(~model->selector & 3);
    } else {
        refresh(0);
        show(3);
    }
}
"""
    trimmed = source.replace('void show(s16);', 'void show();')
    proposed = [('narrow_parameter_prototype_unprototyped_one', trimmed)]

    def run_rule(rule, **kwargs):
        assert rule == 'rule:narrow_parameter_prototype_unprototyped'
        assert kwargs['source'] == source
        return proposed

    monkeypatch.setattr(repair.library_registry, 'run_rule', run_rule)
    digest = hashlib.sha256(source.encode()).hexdigest()
    fact = f'/* decompdecomp narrow selector call: {digest} */'
    assert repair.variants(source, 'update', callees=fact, asm='') == []
    assert repair.variants(source + ' ', 'update', callees=fact, asm='listing') == []
    [(family, child)] = repair.variants(source, 'update', callees=fact, asm='listing')
    assert family == repair.FAMILY
    assert child == trimmed.replace('show(~model->selector & 3);', 'show(((u16)~model->selector) & 3);')
    proposed[0] = ('narrow_parameter_prototype_unprototyped', trimmed.replace('void refresh(u8);', 'void refresh();'))
    assert repair.variants(source, 'update', callees=fact, asm='listing') == []
