"""The commands of a display list in a saved C written again from the words the target stores (app/twin_packets.py)."""
import pytest

from decompnet.app import twin_adapt, twin_packets, twin_statements
from tests.test_twin_fit import ADDRESSES, HEAD, Net, fitted  # noqa: F401

TYPES = HEAD + 'typedef unsigned int u32;\ntypedef struct { u32 w0; u32 w1; } Gfx;\nextern Gfx *D_G;\ntypedef struct { s32 image; s32 wide; s32 pad; s32 tall; } Pic;\n'
START = 'void f(Pic *pic) {\n    Gfx *gp;\n'
WORDS = [('0xE7000000', '0'), ('0xFD100000 | (pic->wide - 1)', 'pic->image'), ('0xF5000100', '0x07000000'), ('0xF2000000', '(pic->wide << 14) | (pic->tall << 2)'),
         ('0xFCFFFFFF', '0xFFFCF279'), ('0xE7000000', '0')]


def blocks(words, cursor='gp'):
    return ''.join(f'    {{ Gfx *g = {cursor}++; g->w0 = {a}; g->w1 = {b}; }}\n' for a, b in words)


TRUTH = TYPES + START + '    gp = D_G;\n' + blocks(WORDS) + '    D_G = gp;\n}\n'


@pytest.fixture
def written(fitted, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'D_G', 0x80100100)

    def make(saved, truth=TRUTH):
        net = Net(tmp_path, truth)
        fit = twin_adapt.Fit(net, net.proj, net.fn, '')
        return fit, twin_packets.sources(fit, saved)
    return make


def test_words_on_the_wrong_commands_and_a_missing_command_are_written_from_the_target(written):
    crossed = [WORDS[0], (WORDS[1][0], WORDS[2][1]), (WORDS[2][0], WORDS[1][1]), (WORDS[4][0], WORDS[3][1]), (WORDS[3][0], WORDS[4][1])]
    saved = TYPES + START + '    Gfx *p0, *p1, *p2, *p3, *p4;\n    gp = D_G;\n' + ''.join(f'    p{k} = gp++;\n' for k in range(5)) \
        + ''.join(f'    p{k}->w0 = {a}; p{k}->w1 = {b};\n' for k, (a, b) in enumerate(crossed)) + '    D_G = gp;\n}\n'
    fit, made = written(saved)
    assert made and 'p0->' not in made[-1] and made[-1].count('gp++') == 6, made
    assert made[-1].index('0xF5000100') < made[-1].index('0xF2000000') < made[-1].index('0xFCFFFFFF')
    assert fit.run(made).exact


def test_a_draft_s_chain_of_pointers_and_what_reads_them_later(written):
    """m2c's form: every pointer eight bytes on from the last, words by byte offset."""
    saved = TYPES.replace('extern Gfx *D_G', '#define M2C_FIELD(expr, type_ptr, offset) (*(type_ptr)((char *)(expr) + (offset)))\nextern Gfx *D_G') \
        + 'void f(Pic *pic) {\n    void *t0;\n    void *t1;\n    void *t2;\n    t0 = D_G;\n' \
        + f'    M2C_FIELD(t0, s32 *, 0) = {WORDS[0][0]};\n    t1 = t0 + 8;\n    M2C_FIELD(t0, s32 *, 4) = 0;\n' \
        + f'    M2C_FIELD(t0, s32 *, 8) = {WORDS[1][0]};\n    M2C_FIELD(t1, s32 *, 4) = {WORDS[1][1]};\n    t2 = t1 + 8;\n' \
        + f'    M2C_FIELD(t1, s32 *, 8) = {WORDS[2][0]};\n    M2C_FIELD(t2, s32 *, 4) = {WORDS[2][1]};\n    D_G = t2 + 8;\n}}\n'
    fit, made = written(saved, TYPES + START + '    gp = D_G;\n' + blocks(WORDS[:3]) + '    D_G = gp;\n}\n')
    assert made and 't0 += 8;' in made[-1] and 'D_G = t0;' in made[-1].replace('(void *) ', '').replace('(t0)', 't0'), made
    assert 't1' not in made[-1] and fit.run(made).score < twin_adapt.Fit(fit.net, fit.proj, fit.fn, '').run([saved]).score + 1


def test_a_list_on_several_ways_is_a_run_on_each(written):
    truth = TYPES + START + '    gp = D_G;\n' + blocks(WORDS[:2]) + '    if (pic->pad) {\n' + blocks(WORDS[2:4]) + '    }\n' + blocks(WORDS[4:]) + '    D_G = gp;\n}\n'
    fit, _ = written(TRUTH, truth)
    assert [len(run) for run in twin_packets.runs(fit.flow, fit.target.words)] == [2, 2, 2]


MACROS = TYPES.replace('extern Gfx *D_G', """#define gRaw(pkt, a, b) { Gfx *_g = (Gfx *)(pkt); _g->w0 = (a); _g->w1 = (b); }
#define gSync(pkt) gRaw(pkt, 0xE7000000, 0)
#define gMode(pkt, a, b) gRaw(pkt, 0xE3000000 | (a), b)
#define gSize(pkt, x, y, s, t) gRaw(pkt, 0xF2000000 | (((x) & 0xFFF) << 12) | ((y) & 0xFFF), ((s) << 16) | (t))
extern Gfx *D_G""")


def drawer(modes, size, tail=''):
    return MACROS + 'void f(Pic *pic) {\n    s32 x = pic->wide;\n    s32 y = pic->tall;\n    gSync(D_G++);\n' + modes + '    gRaw(D_G++, 0xFD100000, pic->image);\n' \
        + '    gRaw(D_G++, 0xE8000000, 0);\n    gRaw(D_G++, 0xF5000100, 0x07000000);\n    gRaw(D_G++, 0xE6000000, 0);\n    gRaw(D_G++, 0xF0000000, 0x0703C000);\n' \
        + size + tail + '}\n'


def test_a_look_alike_s_modes_and_macro_arguments_become_the_target_s(written):
    """The stretch the two set differently is written whole with the target's guards, then the arguments of what both draw."""
    truth = drawer('    if (pic->pad & 0x20) {\n        gMode(D_G++, 0xA01, 0x200000);\n        gMode(D_G++, 0xC00, 0);\n    }\n'
                   '    if (!(pic->pad & 4)) {\n        gRaw(D_G++, 0xFC121824, 0xFF33FFFF);\n        gMode(D_G++, 0x1201, 1);\n    }\n',
                   '    gSize(D_G++, (x + 1) << 2, (y + 1) << 2, 4096, 1024);\n')
    fit, made = written(drawer('    if (pic->pad != 0x20) {\n        gMode(D_G++, 0xA01, 0);\n        gRaw(D_G++, 0xFC119623, 0xFF2FFFFF);\n        gMode(D_G++, 0xC00, 0);\n    }\n',
                               '    gSize(D_G++, x << 2, y << 2, 1024, 1024);\n'), truth)
    assert made and '!= 0x20' not in made[0] and made[0].count('if (') == 2 and made[0].count('D_G++') == 11, made[0]
    body = fit.run(made)
    assert body.exact, body.source
    assert '(x + 1) << 2, (y + 1) << 2, 4096, 1024' in body.source


def test_the_field_a_packed_number_fills():
    assert twin_packets._field(1024, 0x04000400, 0x10000400) == 4096  # (the high half of the two that are the same)
    assert twin_packets._field(1024, 0x04000400, 0x04001000) == 4096
    assert twin_packets._field(3, 0x04000400, 0x10000400) is None


def test_code_that_builds_no_list_is_left_alone(written):
    plain = TYPES + 'void f(Pic *pic) {\n    pic->image = 3;\n    pic->wide = 4;\n    pic->pad = 0x20;\n    pic->tall = 5;\n}\n'
    fit, made = written(plain, plain)
    assert made == [] and twin_packets.runs(fit.flow, fit.target.words) == []


def test_a_sum_with_a_negative_number_is_a_difference():
    writer = twin_statements.Writer.__new__(twin_statements.Writer)
    writer.names, writer.pointers, writer.arrays, writer._points = {('param', 0): 'n'}, {}, False, lambda value, text: False
    assert writer.write(('op', '+', ('param', 0), ('int', 0xffffffff))) == 'n - 1'
