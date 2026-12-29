"""An element of a local array the target stores and the look-alike's C never sets is written (app/twin_frame.py)."""
from types import SimpleNamespace

from decompnet.app import twin_frame

SOURCE = """void f(void) {
    s32 vec[3];

    vec[0] = 0;
    vec[1] = 0;
    use(vec);
}
"""
SW, SWC1 = 0xafa00000, 0xe7a00000


def made(stores):
    ours = {0: ((4, False), ('frame', -16), 0, ('int', 0)), 1: ((4, False), ('frame', -16), 4, ('int', 0))}
    body = SimpleNamespace(source=SOURCE, pairs={0: 0, 1: 1}, flow=SimpleNamespace(stores=ours))
    target = SimpleNamespace(words=[SW, SW, SWC1])
    return twin_frame.sources(body, target, SimpleNamespace(stores={**ours, **stores}), {0: 4, 1: 5}, 'f',
                              lambda value, kind: '16384.0f' if kind == 'float' else str(value))


def test_the_element_after_those_it_sets_is_written_as_a_float():
    [source] = made({2: ((4, True), ('frame', -16), 8, ('float', 0x46800000))})
    assert 'vec[1] = 0;\n    *(f32 *) &vec[2] = 16384.0f;' in source


def test_a_store_outside_the_array_or_of_a_computed_value_is_left():
    assert made({2: ((4, False), ('frame', -16), 12, ('int', 1))}) == []
    assert made({2: ((4, False), ('frame', -16), 8, ('param', 0))}) == []
    assert made({2: ((4, False), ('frame', -16), 4, ('int', 1))}) == []  # (that one is set already)


def test_locals_nothing_names_are_dropped():
    source = 'void f(int *p) {\n    f32 pad[4];\n    s32 used;\n    volatile s32 hw;\n    used = 1;\n    *p = used;\n}\n'
    made = twin_frame.unused(source, 'f')
    assert made == ['void f(int *p) {\n    s32 used;\n    volatile s32 hw;\n    used = 1;\n    *p = used;\n}\n']
    assert twin_frame.unused(made[0], 'f') == []
