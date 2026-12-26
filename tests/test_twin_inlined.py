"""A matched function the target has inlined, put back as a `static inline` copy and a call (app/twin_inlined.py)."""
from types import SimpleNamespace

from decompnet.app import twin_adapt, twin_evidence, twin_inlined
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


def _matched(tmp_path, source, name):
    ADDRESSES.setdefault(name, 0x80003000)
    net = Net(tmp_path, source, name)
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
