"""A look-alike reaching memory through another pointer than the target has it exchanged (app/twin_bases.py)."""
from types import SimpleNamespace

from decompnet.app import twin_bases

CROSS = """void f(float *out, float *p, float *q, float *r) {
    out[0] = q[0] - p[0];
    out[1] = r[0] - p[0];
    out[2] = r[1] - p[1];
}
"""
TWO = """extern void *volatile D_80010000;
void f(void) {
    void *t;

    t = M2C_FIELD(D_80010000, void **, 0x90);
    M2C_FIELD(t, int *, 0x10) = 0;
    M2C_FIELD(t, int *, 0x30) = 0;
}
"""


def test_a_parameter_is_exchanged_on_all_the_lines_that_differ_first():
    first = twin_bases.exchanges(CROSS, 'f', [3, 4])[0]
    assert 'out[0] = q[0] - p[0];' in first
    assert first != CROSS and first.split('\n')[2] != CROSS.split('\n')[2] and first.split('\n')[3] != CROSS.split('\n')[3]
    assert any('out[1] = r[0] - q[0];' in s and 'out[2] = r[1] - q[1];' in s for s in twin_bases.exchanges(CROSS, 'f', [3, 4]))


def test_a_global_read_once_goes_through_a_local():
    held = [s for s in twin_bases.exchanges(TWO, 'f', [6]) if 'twin_held' in s]
    assert held and 'twin_held = D_80010000;' in held[0] and 't = M2C_FIELD(twin_held, void **, 0x90);' in held[0]
    assert 'M2C_FIELD(twin_held, int *, 0x10) = 0;' in held[0] and 'M2C_FIELD(t, int *, 0x30) = 0;' in held[0]


def test_only_another_base_value_at_the_same_offset_counts():
    def flow(base):
        return SimpleNamespace(loads={0: ((4, True, False), base, 8)}, stores={})
    words = [0x8c440008]  # lw $a0, 8($v0)
    body = SimpleNamespace(pairs={0: 0}, words=words, flow=flow(('param', 1)))
    target = SimpleNamespace(words=words)
    assert twin_bases.differing(body, target, flow(('param', 2)), {0: 3}, {}.get) == [3]
    assert twin_bases.differing(body, target, flow(('param', 1)), {0: 3}, {}.get) == []
    body.flow = flow(('load', (4, True, False), ('address', 'D_X', 0), 0))
    there = flow(('load', (4, True, False), ('address', 0x80010000, 0), 0))
    assert twin_bases.differing(body, target, there, {0: 3}, {'D_X': 0x80010000}.get) == []
