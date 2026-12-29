"""A matched function the target has inlined, put back as a `static inline` copy and a call (app/twin_inlined.py)."""
import io
import json
import struct
from types import SimpleNamespace

import pytest
from elftools.elf.elffile import ELFFile

from decompnet.app import twin_adapt, twin_evidence, twin_inlined
from decompnet.repairs.owned.symbols import Symbol, SymbolTable
from tests.test_twin_fit import ADDRESSES, HEAD, Net, fitted  # noqa: F401

TYPES = 'typedef struct { char pad0[0x20]; s32 step; s32 rate[2]; u8 kind; u8 low; u8 high; } Tone;\n'
BODY = '''    s32 n;
    n = *data;
    data++;
    if (n == 0) {
        n = 1;
    }
    tone->kind = n;
    tone->step = 960 / n;
    tone->low = *data;
    data++;
    tone->rate[0] = tone->low * tone->step + 3;
    tone->high = *data;
    data++;
    tone->rate[1] = (tone->high - tone->low) ^ tone->step;
'''
DONOR = HEAD + TYPES + 'extern s16 D_C2;\nu8 *readTone(Tone *tone, u8 *data) {\n' + BODY + '    return data;\n}\n'
CALLER = '''s32 f(Tone *arg0, u8 *arg1, u8 *arg2) {
%s    n = arg1[0];
    play(n);
%s    return n;
}
'''
TRUTH = HEAD + TYPES + 'static __inline__ u8 *readTone(Tone *tone, u8 *data) {\n' + BODY + '    return data;\n}\n' \
    + CALLER % ('    s32 n;\n', '    readTone(arg0, arg2 + n * 8);\n')
SAVED = HEAD + CALLER.replace('Tone *', 'char *') % ('    s32 n;\n    u8 *e;\n    s32 k;\n', '''    e = arg2 + n * 8;
    k = e[0];
    if (k == 0) {
        k = 1;
    }
    *(u8 *)(arg0 + 0x2C) = k;
    *(s32 *)(arg0 + 0x20) = 960 / k;
    *(u8 *)(arg0 + 0x2D) = e[1];
    *(s32 *)(arg0 + 0x24) = *(u8 *)(arg0 + 0x2D) * *(s32 *)(arg0 + 0x20) + 3;
    *(u8 *)(arg0 + 0x2E) = e[2];
    *(s32 *)(arg0 + 0x28) = (*(u8 *)(arg0 + 0x2E) - *(u8 *)(arg0 + 0x2D)) ^ *(s32 *)(arg0 + 0x20);
''')


def _linked(net):
    """The function's code with the addresses it calls and reads in it, as a game has them."""
    code, relocs = bytearray(net.fn['target']), json.loads(net.fn['relocs'])
    for row in relocs:
        offset, kind, address = row
        if kind == 6 and address == ADDRESSES.get('.rodata'):  # (the toy judge names every number of a file's pool alike)
            row[2] = address = address + (int.from_bytes(code[offset + 2:offset + 4], 'big'))
        if kind == 4:
            code[offset:offset + 4] = (3 << 26 | address >> 2 & 0x3ffffff).to_bytes(4, 'big')
        elif kind in (5, 6):
            code[offset + 2:offset + 4] = (address + 0x8000 >> 16 if kind == 5 else address & 0xffff).to_bytes(2, 'big')
    net.fn.update(target=bytes(code), relocs=json.dumps(relocs))
    return net


def _matched(tmp_path, source, name):
    ADDRESSES.setdefault(name, 0x80003000)
    net = _linked(Net(tmp_path, source, name))
    return {**net.fn, 'id': 9, 'status': 'matched', 'matched_source': source, 'n_insns': len(net.fn['target']) // 4}


def test_an_inlined_function_is_found_and_called(fitted, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'readTone', 0x80003000)
    donor, net = _matched(tmp_path, DONOR, 'readTone'), Net(tmp_path, TRUTH)
    rows = SimpleNamespace(all=lambda sql, *a: [donor], one=lambda sql, *a: donor)
    net.project_store = lambda pid: rows
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    assert twin_inlined.donors(net, net.proj, net.fn, fit.target.words) == [donor]
    made = twin_inlined.sources(net, net.proj, net.fn, fit, SAVED)
    assert made and 'static __inline__ u8 *readTone_inline(Tone *tone, u8 *data) {' in made[0]
    assert 'readTone_inline(arg0, arg2 + n * 8);' in made[0] and 'u8 *e;' not in made[0] and 's32 k;' not in made[0], made[0]
    alone = twin_adapt.Fit(net, net.proj, net.fn, '').run([SAVED])
    body = fit.run(made)
    assert body.exact and not alone.exact, (alone.score, body.score, body.source)


def test_a_local_that_only_the_replaced_lines_set_is_not_passed():
    from decompnet.app.twin_statements import Unwritten
    value = ('op', '+', ('param', 2), ('int', 8))

    class Writer:
        names, text = {}, ()

        def write(self, value):
            raise Unwritten
    held = {value: [('e', 12), ('p', 30)]}
    assert twin_inlined._first(Writer(), [value], held, (20, 25)) == 'e'
    assert twin_inlined._first(Writer(), [value], held, (10, 25)) == 'p'
    with pytest.raises(Unwritten):
        twin_inlined._first(Writer(), [value], {value: [('e', 12)]}, (10, 25))


def test_two_functions_that_differ_in_what_they_call_are_each_put_in_their_place(fitted, tmp_path, monkeypatch):  # noqa: F811
    """A sine and a cosine wrapper, their numbers named after where they lie in the game and copied for each place they are inlined."""
    head = HEAD + 'typedef float f32; typedef double f64;\ns16 sinTable(s32); s16 cosTable(s32);\n'
    wrap = '%sf32 %s(f32 angle) {\n    f32 x;\n    s32 at;\n    x = angle;\n    while (x < 0.0f) {\n        x = (f64)x + %s;\n    }\n' \
           '    at = (s32)((f64)x * %s);\n    return (f64)%s(at & 0xFFFF) * %s;\n}\n'
    literals = '6.25', '10430.5', '0.0078125'
    names = {'sinTable': 0x80003100, 'cosTable': 0x80003200, 'sine': 0x80003300, 'cosine': 0x80003400, 'D_K': 0x80200000, '.rodata': 0x80210000}
    for name, address in names.items():
        monkeypatch.setitem(ADDRESSES, name, address)
    data = {0x80200000: struct.pack('>ddd', *(float(x) for x in literals))}
    monkeypatch.setattr(Net, 'reader', lambda self, proj, fn: lambda address, size: data[address & 0xffff0000][address & 0xffff:][:size])
    body = 'void f(f32 *out, f32 turn) {\n    f32 s;\n    f32 c;\n%s    out[0] = c;\n    out[1] = s;\n}\n'
    truth = head + ''.join(wrap % ('static __inline__ ', name, literals[0], literals[1], table, literals[2])
                           for name, table in (('cosine', 'cosTable'), ('sine', 'sinTable'))) + body % '    c = cosine(turn);\n    s = sine(turn);\n'
    written = ''.join(f'    a = turn;\n    while (a < 0.0f) {{\n        a = (f64)a + {literals[0]};\n    }}\n    n = (s32)((f64)a * {literals[1]});\n'
                      f'    {to} = (f64){table}(n & 0xFFFF) * {literals[2]};\n' for to, table in (('c', 'cosTable'), ('s', 'sinTable')))
    saved = head + body % ('    f32 a;\n    s32 n;\n' + written)
    named = head + 'extern f64 D_K[3];\n'
    donors = [{**_matched(tmp_path, named + wrap % ('', name, 'D_K[0]', 'D_K[1]', table, 'D_K[2]'), name), 'id': k}
              for k, (name, table) in enumerate((('cosine', 'cosTable'), ('sine', 'sinTable')), 8)]
    net = _linked(Net(tmp_path, truth))
    data[0x80210000] = ELFFile(io.BytesIO(net._compile(net.proj, '', truth, net.fn).obj)).get_section_by_name('.rodata').data()
    words = twin_evidence.words(net.fn['target'], True)
    found = [twin_inlined.regions(twin_evidence.words(d['target'], True), words) for d in donors]
    assert [len(f) for f in found] == [1, 1] and found[0][0][1] < found[1][0][0]
    made = twin_inlined.sources(net, net.proj, net.fn, twin_adapt.Fit(net, net.proj, net.fn, ''), saved, donors)
    assert 'c = cosine_inline(turn);' in made[0] and 's = sine_inline(turn);' in made[0] and 's32 n;' not in made[0].split('void f(')[1] and 'D_K[' not in made[0].replace('D_K[3]', ''), made[0]
    body = twin_adapt.Fit(net, net.proj, net.fn, '').run(made)
    assert body.exact, (body.score, [r for r in body.rows if r[0] != ' '], body.source)


def test_numbers_read_by_name_are_written_only_where_another_place_holds_the_same():
    source = 'extern f64 D_K[2];\nextern f32 D_V;\nf64 g(f64 x) {\n    D_V = 1.0f;\n    return x * D_K[1] + D_V;\n}\n'
    wide, single = (8, False, True), (4, False, True)
    mine = SimpleNamespace(loads={1: (wide, ('int', 0x80100000), 8), 2: (single, ('int', 0x80100000), 0x20)})
    its = SimpleNamespace(loads={5: (wide, ('int', 0x80100000), 0x48), 6: (single, ('int', 0x80100000), 0x20)})
    symbols = SimpleNamespace(resolve={'D_K': 0x80100000, 'D_V': 0x80100020}.get)
    made = twin_inlined.constants(source, mine, its, [(5, 6, {})], lambda a, size: struct.pack('>d', -2.5)[:size], symbols, True)
    assert 'x * (-2.5) + D_V' in made and 'D_V = 1.0f' in made
    other = twin_inlined.constants(source, mine, its, [(5, 6, {})], lambda a, size: struct.pack('>d', float(a & 0xff)), symbols, True)
    assert other == source


def test_elements_stored_in_order_step_the_pointer_where_the_target_does(fitted):  # noqa: F811
    from decompnet.app import twin_records
    rows = [f'    ((s32 *) p)[{k}] = n;\n' if k % 2 else f'    p[{k}] = {k};\n' for k in range(6)]
    saved = HEAD + 'void f(s32 *p, s32 n) {\n' + ''.join(rows) + '}\n'
    truth = HEAD + 'void f(s32 *p, s32 n) {\n' + ''.join(f'    *p++ = {"n" if k % 2 else k};\n' for k in range(6)) + '}\n'
    fit, body = fitted(saved, truth)
    assert body.exact and '*p++ = n;' in body.source, (fit.log, body.source)
    assert twin_records.stepped(saved, 'f', [0] * 40) == []  # (nothing in the target steps)
    assert twin_records.stepped(saved.replace('    ((s32 *) p)[5]', '    play(p[1]);\n    ((s32 *) p)[5]').replace('p[4]', 'p[7]'), 'f', fit.target.words) == []


def test_a_function_that_shares_little_is_not_called(fitted, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'readTone', 0x80003000)
    other = HEAD + 's32 readTone(s32 *p, s32 n) {\n    s32 i;\n    s32 got;\n    got = 0;\n    for (i = 0; i < n; i++) {\n        got += p[i] * 5;\n        wait(got);\n    }\n    return got;\n}\n'
    donor, net = _matched(tmp_path, other, 'readTone'), Net(tmp_path, TRUTH)
    net.project_store = lambda pid: SimpleNamespace(all=lambda sql, *a: [donor], one=lambda sql, *a: donor)
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    words = twin_evidence.words(net.fn['target'], True)
    assert twin_inlined.donors(net, net.proj, net.fn, words) == []
    assert twin_inlined.region(twin_evidence.words(donor['target'], True), words) is None


def test_a_name_both_files_declare_is_declared_once():
    copied = 'extern s32 D_A[];\nvoid play(s32, s32);\nstatic __inline__ s32 g_inline(void) { s32 x; x = D_A[0]; play(x, 1); return x; }\n'
    caller = 'extern s32 D_A;\nvoid play(s32);\ns32 f(void) {\n    play(3);\n    return g_inline();\n}\n'
    mine, theirs = twin_inlined.once(copied, caller, 'f', '')
    assert 'extern s32 D_A[];' in mine and 'D_A' not in theirs   # only the copy uses it
    assert 'void play' not in mine and 'void play(s32);' in theirs  # the caller calls it too
    line = 's16 one(s32); s16 two(s32);\n'
    assert twin_inlined.once(line, 'extern s16 one(s32);\nvoid f(void) {\n    one(1);\n}\n', 'f', '')[0] == ' s16 two(s32);\n'
    assert twin_inlined.once('void stop(s32);\n', 'void f(void) {\n}\n', 'f', 'void stop(int);')[0] == ''


def test_what_nothing_reads_goes_and_an_argument_set_for_the_call_alone_is_written_in_it():
    source = 'void f(char *a) {\n    f64 k;\n    char *e;\n\n    k = D_K;\n    e = a + 4;\n    g_inline(a, e);\n}\n'
    assert twin_inlined.direct(twin_inlined.unread(source, 'f'), 'f', 'g_inline') == 'void f(char *a) {\n\n    g_inline(a, a + 4);\n}\n'
    kept = 'void f(char *a) {\n    char *e;\n    e = next(a);\n    e++;\n    g_inline(a, e);\n    h(e);\n}\n'
    assert twin_inlined.direct(twin_inlined.unread(kept, 'f'), 'f', 'g_inline') == kept


def test_a_local_that_goes_on_from_a_parameter_is_that_parameter():
    source = 'u8 *f(u8 *data) {\n    u8 *p;\n    s32 n;\n    n = *data;\n    p = data + 1;\n    n += *p;\n    p += n;\n    return p;\n}\n'
    assert twin_inlined.taken_over(source, 'f') == 'u8 *f(u8 *data) {\n    s32 n;\n    n = *data;\n    data += 1;\n    n += *data;\n    data += n;\n    return data;\n}\n'
    both = source.replace('return p;', 'return p - data;')
    assert twin_inlined.taken_over(both, 'f') == both


RAY = 'typedef float f32;\ntypedef struct { f32 x; f32 y; f32 z; } V;\ntypedef struct { V a; V b; V d; f32 len; s32 kind; } Ray;\ns32 hit(Ray *, s32);\n'
SETS = ''.join(f'    o->a.{c} = a[{k}];\n' for k, c in enumerate('xyz')) + ''.join(f'    o->b.{c} = b[{k}];\n' for k, c in enumerate('xyz')) \
    + ''.join(f'    o->d.{c} = b[{k}] - a[{k}];\n' for k, c in enumerate('xyz')) + '    o->len = o->d.x * o->d.x + o->d.z * o->d.z;\n    o->kind = 3;\n'


def test_a_record_on_the_caller_s_frame_is_one_local_of_the_donor_s_type(fitted, tmp_path, monkeypatch):  # noqa: F811
    """m2c makes arrays of the frame's words, and none of them is the record the inlined function takes."""
    monkeypatch.setitem(ADDRESSES, 'setRay', 0x80003000)
    monkeypatch.setitem(ADDRESSES, 'hit', 0x80003500)
    donor = _matched(tmp_path, HEAD + RAY + 'void setRay(Ray *o, f32 *a, f32 *b) {\n' + SETS + '}\n', 'setRay')
    truth = HEAD + RAY + 'static __inline__ void setRay(Ray *o, f32 *a, f32 *b) {\n' + SETS + '}\n' \
        's32 f(f32 *a, f32 *b) {\n    Ray r;\n    setRay(&r, a, b);\n    if (hit(&r, 1)) {\n        return 1;\n    }\n    return r.kind;\n}\n'
    net = _linked(Net(tmp_path, truth))
    net.project_store = lambda pid: SimpleNamespace(all=lambda sql, *a: [donor], one=lambda sql, *a: donor)
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    saved = HEAD + 'typedef float f32;\ns32 hit(f32 *, s32);\ns32 f(f32 *arg0, f32 *arg1) {\n    f32 sp10[6];\n    f32 sp28[4];\n    s32 sp38;\n' \
        + ''.join(f'    sp10[{k}] = arg0[{k}];\n' for k in range(3)) + ''.join(f'    sp10[{k + 3}] = arg1[{k}];\n' for k in range(3)) \
        + ''.join(f'    sp28[{k}] = arg1[{k}] - arg0[{k}];\n' for k in range(3)) + '    sp28[3] = sp28[0] * sp28[0] + sp28[2] * sp28[2];\n    sp38 = 3;\n' \
        '    if (hit(sp10, 1)) {\n        return 1;\n    }\n    return sp38;\n}\n'
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    made = twin_inlined.sources(net, net.proj, net.fn, fit, saved, [donor])
    assert made and 'Ray inlinedRecord;' in made[0] and 'setRay_inline(&inlinedRecord, arg0, arg1);' in made[0], made
    assert 'sp10' not in made[0] and 'sp38' not in made[0] and 'if (hit(' in made[0], made[0]
    body = fit.run(made)
    assert body.exact, body.source


def test_words_copied_one_by_one_into_a_member_are_one_assignment():
    parts, place = [(0, 4, 's32', 'kind'), (0x24, 12, 'V', 'at')], '((f32 *) ((char *) &rec + 0x20))'
    copies = [f'{place}[{k + 1}] = from[{k}]' for k in range(3)]
    assert twin_inlined._copied(f'if (g(from), {", ".join(copies)}, 1)', 'rec', parts) == 'if (g(from), rec.at = *(V *) from, 1)'
    assert twin_inlined._copied('; '.join(copies[:2]) + ';', 'rec', parts) == '; '.join(copies[:2]) + ';'  # (not all of it)
    crossed = ', '.join([copies[0], copies[2], copies[1]])
    assert twin_inlined._copied(crossed, 'rec', parts) == crossed


def test_a_copy_that_returns_a_narrow_local_is_narrow_and_so_is_what_takes_it():
    copy = 'static __inline__ s32 count_inline(u8 *p) {\n    s16 i;\n    for (i = 0; p[i]; i++) {\n    }\n    return i;\n}\n'
    caller = 's32 f(u8 *p) {\n    s32 n;\n    s32 other;\n    n = count_inline(p);\n    other = n + 1;\n    return other;\n}\n'
    made = twin_inlined.narrowed(copy + caller, 'f', 'count_inline')
    assert 'static __inline__ s16 count_inline(' in made and '    s16 n;\n    s32 other;' in made
    assert twin_inlined.narrowed(copy.replace('s16 i', 's32 i') + caller, 'f', 'count_inline') is None


BITS = 'typedef struct { u8 bits; u8 *ptr; s32 buf; } Bits;\n'
READ = 's32 %s(s32 count, Bits *b) {\n    s32 result = 0;\n    s32 mask = 1;\n    while (--count >= 0) {\n        if (b->bits == 0) {\n            b->buf = b->ptr[1];\n' \
       '            b->bits = 0x10;\n            b->ptr += 2;\n        }\n        if (b->buf & 1) {\n            result |= mask;\n        }\n        mask <<= 1;\n' \
       '        b->buf >>= 1;\n        b->bits--;\n    }\n    return result;\n}\n'


def test_a_function_inlined_once_for_its_effect_and_once_for_its_result(fitted, tmp_path, monkeypatch):  # noqa: F811
    """The compiler drops what makes a result nobody reads, and `count - 1` in the function is `i - 3` in the target: `i - 2` was passed."""
    monkeypatch.setitem(ADDRESSES, 'readBits', 0x80003000)
    donor = _matched(tmp_path, HEAD + BITS + READ % 'readBits', 'readBits')
    truth = HEAD + BITS + 'static __inline__ ' + READ % 'readBits' + 's32 f(s32 *e, Bits *b, s32 i) {\n    readBits(e[3], b);\n    if (i < 2) {\n' \
        '        return i;\n    }\n    return readBits(i - 2, b) | (1 << i);\n}\n'
    net = _linked(Net(tmp_path, truth))
    net.project_store = lambda pid: SimpleNamespace(all=lambda sql, *a: [donor], one=lambda sql, *a: donor)
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    loop = '    while (--count >= 0) {\n        if (b->bits == 0) {\n            b->buf = b->ptr[1];\n            b->bits = 0x10;\n            b->ptr += 2;\n        }\n%s' \
           '        b->buf >>= 1;\n        b->bits--;\n    }\n'
    saved = HEAD + BITS + 's32 f(s32 *e, Bits *b, s32 i) {\n    s32 count;\n    s32 result;\n    s32 mask;\n    count = e[3];\n' + loop % '' \
        + '    if (i < 2) {\n        return i;\n    }\n    result = 0;\n    mask = 1;\n    count = i - 2;\n' \
        + loop % '        if (b->buf & 1) {\n            result |= mask;\n        }\n        mask <<= 1;\n' + '    return result | (1 << i);\n}\n'
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    made = twin_inlined.sources(net, net.proj, net.fn, fit, saved, [donor])
    assert made and 'result = readBits_inline(i - 2, b);' in made[0] and '    readBits_inline(e[3], b);' in made[0], made and made[0]
    assert fit.run(made).exact


def test_the_caller_s_own_lines_among_the_replaced_ones_stay():
    """An outer loop's head and its second counter sit among the inlined function's first instructions."""
    code = 'void f(s32 *p, s32 n) {\n    s32 i, at, k;\n    i = 0;\n    at = 0;\nagain:\n    k = 0;\n    work(p, k);\n    g(at, i);\n    if (++i < n) goto again;\n}\n'
    start, end = code.index('    at = 0;'), code.index('    g(at')
    writer = SimpleNamespace(code=code, span=(0, len(code)))
    assert twin_inlined._caller_s(writer, start, end, '') == ['    at = 0;', 'again:']
    assert twin_inlined._caller_s(writer, start, end, 'at = ') == ['again:']


def test_a_word_of_a_float_member_is_a_float():
    record = 'typedef struct { f32 x, y; f32 z; } V;\ntypedef struct { V a; s32 n; } R;\n'
    source = record + 'f32 f(f32 *p) {\n    s32 sp14[2];\n    s32 sp1C;\n    p[0] = sp14[1];\n    return sp1C;\n}\n'
    made = twin_inlined.framed(source, 'f', [('rec', 'R', 0x14, 16, [(0, 12, 'V', 'a'), (12, 4, 's32', 'n')], '')])
    assert 'p[0] = ((f32 *) ((char *) &rec + 0x0))[1];' in made
    source = source.replace('0x1C', '0x20').replace('sp1C', 'sp20')
    assert '(*((s32 *) ((char *) &rec + 0xc)))' in twin_inlined.framed(source, 'f', [('rec', 'R', 0x14, 16, [(0, 12, 'V', 'a'), (12, 4, 's32', 'n')], '')])
    kept = source.replace('    p[0]', '    sp14[1] = 7;\n    p[0]')
    assert '((s32 *) ((char *) &rec + 0x0))[1] = 7;' in twin_inlined.framed(kept, 'f', [('rec', 'R', 0x14, 16, [(0, 12, 'V', 'a'), (12, 4, 's32', 'n')], '')])


def test_members_declared_together_are_read_one_by_one():
    assert twin_inlined._apart('typedef struct { f32 x, y; u8 a[2], b; } Q;\ns32 a, b;\n') == 'typedef struct { f32 x; f32 y; u8 a[2]; u8 b; } Q;\ns32 a, b;\n'


def test_what_the_result_may_go_to():
    code = 's32 f(s32 n) {\n    s32 at, got;\n    at = 0;\n    got = 0;\n    if (n) {\n        s32 k = n;\n        got = k + 1;\n    }\n    return got + at;\n}\n'
    writer = SimpleNamespace(code=code, span=(0, len(code)))
    assert twin_inlined._results(writer, code.index('    at = 0'), code.index('    return'), 's32') == ['got = ', '']


def test_a_matrix_the_function_fills_is_one_local_of_the_caller_s(fitted, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'scaleF', 0x80003000)
    monkeypatch.setitem(ADDRESSES, 'toFixed', 0x80003500)
    head = HEAD + 'typedef float f32;\nvoid toFixed(f32 *, s32 *);\n'
    fill = '%svoid scaleF(f32 mf[4][4], f32 x, f32 y, f32 z) {\n    s32 i, j;\n    for (i = 0; i < 4; i++) {\n        for (j = 0; j < 4; j++) {\n' \
           '            mf[i][j] = 0.0f;\n        }\n    }\n    mf[0][0] = x;\n    mf[1][1] = y;\n    mf[2][2] = z;\n    mf[3][3] = 1.0f;\n}\n'
    donor = _matched(tmp_path, head + fill % '', 'scaleF')
    net = _linked(Net(tmp_path, head + fill % 'static __inline__ ' + 'void f(s32 *m, f32 x, f32 y, f32 z) {\n    f32 mf[4][4];\n    scaleF(mf, x, y, z);\n    toFixed((f32 *)mf, m);\n}\n'))
    net.project_store = lambda pid: SimpleNamespace(all=lambda sql, *a: [donor], one=lambda sql, *a: donor)
    monkeypatch.setattr(twin_inlined, '_CACHE', type(twin_inlined._CACHE)())
    saved = head + 'void f(s32 *arg0, f32 arg1, f32 arg2, f32 arg3) {\n    f32 sp10[16];\n    f32 *row;\n    f32 *at;\n    s32 i;\n    s32 j;\n    row = sp10;\n' \
        '    for (i = 0; i < 4; i++) {\n        at = row;\n        for (j = 0; j < 4; j++) {\n            *at = 0.0f;\n            at += 1;\n        }\n' \
        '        row += 4;\n    }\n    sp10[0] = arg1;\n    sp10[5] = arg2;\n    sp10[10] = arg3;\n    sp10[15] = 1.0f;\n    toFixed(sp10, arg0);\n}\n'
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    made = twin_inlined.sources(net, net.proj, net.fn, fit, saved, [donor])
    assert made and 'f32 inlinedRecord[4][4];' in made[0] and 'scaleF_inline(inlinedRecord, arg1, arg2, arg3);' in made[0], made and made[0]
    assert fit.run(made).exact


def test_an_inlined_copy_reads_the_globals_the_target_reads():
    """The copy kept the donor's function pointer, `D_8023C890()`, where the target calls `D_8023C770`."""
    syms = SymbolTable([Symbol('D_8023C890', 0x8023C890), Symbol('D_8023C770', 0x8023C770)])
    donor = {'relocs': json.dumps([[0, 5, 0x8023C890], [4, 6, 0x8023C890]])}
    target = {'relocs': json.dumps([[40, 5, 0x8023C770], [44, 6, 0x8023C770]])}
    source = 'extern void (*D_8023C890)(void);\nvoid f(void) { D_8023C890(); }\n'
    out = twin_inlined.globals_renamed(source, donor, target, [(10, 11, {0: 10, 1: 11})], syms)
    assert out == 'extern void (*D_8023C770)(void);\nvoid f(void) { D_8023C770(); }\n'
    # read at the same place by both, nothing changes
    assert twin_inlined.globals_renamed(source, donor, donor, [(0, 1, {0: 0, 1: 1})], syms) == source


def test_a_function_pointer_the_copy_calls_otherwise_is_declared_once_and_takes_any_arguments():
    caller = 'extern s32 (*handler)(s32);\nvoid f(void) {\n    g_inline();\n}\n'
    copied = 'extern void (*handler)(void);\nstatic __inline__ void g_inline(void) {\n    handler();\n}\n'
    copied, caller = twin_inlined.once(copied, caller, 'f', '')
    assert copied.startswith('static __inline__')
    made = twin_inlined.any_arguments(caller.replace('void f', copied + 'void f'))
    assert made.startswith('extern s32 (*handler)();\n')
    kept = 'extern s32 (*handler)(s32);\nvoid f(void) {\n    handler(1);\n}\n'
    assert twin_inlined.any_arguments(kept) == kept


def test_a_donor_whose_lines_were_taken_goes_first_once(monkeypatch):
    tried = []

    def one_order(net, proj, fn, fit, source, inside):
        tried.append([d['name'] for d in inside])
        first = inside[0]['name']
        return [f'{first} {n}' for n in range(12)], {'b'} if first == 'a' else set()
    monkeypatch.setattr(twin_inlined, '_sources', one_order)
    made = twin_inlined.sources(None, {}, {}, None, '', [{'name': 'a'}, {'name': 'b'}])
    assert tried == [['a', 'b'], ['b', 'a']] and made[:4] == ['a 0', 'b 0', 'a 1', 'b 1'] and len(made) == twin_inlined.STARTS
