"""A look-alike's parameters laid out as the target reads them (app/twin_params.py)."""
import pytest

from decompnet.app import twin_adapt, twin_params
from tests.test_twin_fit import ADDRESSES, HEAD, Net, fitted  # noqa: F401

TYPES = HEAD + 'typedef unsigned char u8;\ntypedef unsigned int u32;\ntypedef struct { u8 r; u8 g; u8 b; } Tint;\nextern Tint *D_T;\n' \
    'typedef struct { s32 color; s32 x; s32 y; s32 wide; s32 mode; s32 kind; } Quad;\n'.replace('typedef unsigned char u8;\n', '', 1)
BODY = '''    q->x = x + 1;
    q->y = y * 3;
    q->wide = wide;
    q->color = {color} | alpha;
    if ({test}) {{
        q->mode = 4;
    }}
    if (smooth) {{
        q->kind = 7;
    }}
}}
'''
SAVED = TYPES + 'void f(Quad *q, s32 x, s32 y, s32 wide, u8 alpha, s32 blend, s32 smooth) {\n' \
    + BODY.format(color='(D_T->r << 24) | (D_T->g << 16) | (D_T->b << 8)', test='blend')
TRUTH = TYPES + 'void f(Quad *q, s32 x, s32 y, s32 wide, s32 blend, s32 smooth, u8 red, u8 green, u8 blue, u8 alpha) {\n' \
    + BODY.format(color='(red << 24) | (green << 16) | (blue << 8)', test='blend || alpha != 0xFF')


@pytest.fixture
def described(fitted, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'D_T', 0x80100200)

    def make(saved, truth):
        net = Net(tmp_path, truth)
        fit = twin_adapt.Fit(net, net.proj, net.fn, '')
        return fit, fit.described(saved)[1]
    return make


def test_the_list_is_the_target_s_and_a_record_s_members_become_parameters(described):
    fit, writer = described(SAVED, TRUTH)
    [source] = twin_params.rearranged(writer)
    assert 'void f(Quad *q, s32 x, s32 y, s32 wide, s32 blend, s32 smooth, unsigned char r, unsigned char g, unsigned char b, u8 alpha)' in source
    assert '(r << 24) | (g << 16) | (b << 8)' in source and 'D_T->' not in source
    body = fit.run([SAVED])
    assert body.exact, body.source
    assert 'if (blend || alpha != 255)' in body.source


def test_the_same_list_is_left_alone(described):
    _, writer = described(TRUTH.replace('x + 1', 'x + 9'), TRUTH)
    assert twin_params.rearranged(writer) == [] and twin_params.tests(writer) == []


def test_a_word_above_the_frame_with_nothing_read_before_it_is_no_parameter(described, monkeypatch):
    plain = 'void f(Quad *q) {\n    q->x = %d;\n}\n'
    _, writer = described(TYPES + plain % 9, TYPES + plain % 1)
    monkeypatch.setattr(twin_params, '_widths', lambda flow: {4: (4, True)})
    assert twin_params.rearranged(writer) == []


def test_a_packed_word_is_read_by_its_fields_whichever_way_it_nests():
    r, g, b = (('param', n) for n in (1, 2, 3))
    high, mid = ('op', '*', r, ('int', 0x10000)), ('op', '*', ('op', '&', g, ('int', 255)), ('int', 0x100))
    wanted = {0x10000: r, 0x100: g, 1: b}
    assert twin_params._fields(('op', '|', b, ('op', '|', high, mid))) == wanted == twin_params._fields(('op', '|', ('op', '|', high, b), mid))
    assert twin_params._fields(('op', '|', b, r)) == {} == twin_params._fields(high)
