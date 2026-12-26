"""Matched functions the target has inlined, found by what they store (app/twin_stores.py) and called in the saved C (app/twin_calls.py)."""
import re
from types import SimpleNamespace

from decompnet.app import twin_adapt, twin_calls, twin_fit_autopilot, twin_inlined, twin_stores
from decompnet.arch.mips_flow import Flow
from tests.test_twin_fit import ADDRESSES, HEAD, Net, fitted, lane, near  # noqa: F401
from tests.test_twin_inlined import _linked, _matched

FLOATS = HEAD + 'typedef float f32;\nvoid show(f32 *);\n'
PRODUCT = '''%svoid turn(f32 *a, f32 *b, f32 *out) {
    out[0] = a[0] * b[0] + a[2] * b[1];
    out[1] = a[1] * b[0] + a[3] * b[1];
    out[2] = a[0] * b[2] + a[2] * b[3];
    out[3] = a[1] * b[2] + a[3] * b[3];
}
'''
CALLER = '''void f(f32 *arg0, f32 *arg1, f32 *arg2, f32 *arg3) {
    f32 m[4];
    turn(arg0, arg1, m);
    turn(m, arg2, arg3);
    show(arg3);
}
'''
# what m2c makes of it: the values the second product reads are the registers the first one stored
SAVED = FLOATS + '''void f(f32 *arg0, f32 *arg1, f32 *arg2, f32 *arg3) {
    f32 sp10;
    f32 sp14;
    f32 sp18;
    f32 sp1C;
    f32 temp_f0;
    f32 temp_f2;
    f32 temp_f4;
    f32 temp_f6;

    temp_f0 = arg0[0] * arg1[0] + arg0[2] * arg1[1];
    sp10 = temp_f0;
    temp_f2 = arg0[1] * arg1[0] + arg0[3] * arg1[1];
    sp14 = temp_f2;
    temp_f4 = arg0[0] * arg1[2] + arg0[2] * arg1[3];
    sp18 = temp_f4;
    temp_f6 = arg0[1] * arg1[2] + arg0[3] * arg1[3];
    sp1C = temp_f6;
    arg3[0] = temp_f0 * arg2[0] + temp_f4 * arg2[1];
    arg3[1] = temp_f2 * arg2[0] + temp_f6 * arg2[1];
    arg3[2] = temp_f0 * arg2[2] + temp_f4 * arg2[3];
    arg3[3] = temp_f2 * arg2[2] + temp_f6 * arg2[3];
    show(arg3);
}
'''


def _found(net, donors):
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    return fit, twin_stores.copies(net.proj, net.fn, fit, donors)


def _addresses(monkeypatch, **names):
    for name, address in names.items():
        monkeypatch.setitem(ADDRESSES, name, address)


def test_products_that_feed_each_other_are_found_and_called(fitted, tmp_path, monkeypatch):  # noqa: F811
    _addresses(monkeypatch, turn=0x80003000, show=0x80003100)
    donor = _matched(tmp_path, FLOATS + PRODUCT % '', 'turn')
    net = _linked(Net(tmp_path, FLOATS + PRODUCT % 'static __inline__ ' + CALLER))
    fit, found = _found(net, [donor])
    assert [(copy.name, len(copy.pairs)) for copy in found] == [('turn', 4), ('turn', 4)]
    made = twin_calls.sources(net.fn, fit, SAVED, found)
    body = made[0][made[0].index('void f('):]
    assert re.findall(r'turn_inline\((.*)\);', body) == ['arg0, arg1, inlinedFrame10', 'inlinedFrame10, arg2, arg3'], made[0]
    assert 'f32 inlinedFrame10[4];' in body and 'temp_f' not in body and not re.search(r'\bsp1', body), body
    alone = twin_adapt.Fit(net, net.proj, net.fn, '').run([SAVED])
    done = twin_adapt.Fit(net, net.proj, net.fn, '').run(made)
    assert done.exact and not alone.exact, (alone.score, done.score, done.source)


def test_a_function_that_only_stores_alike_in_part_is_not_found(fitted, tmp_path, monkeypatch):  # noqa: F811
    _addresses(monkeypatch, turn=0x80003000, show=0x80003100)
    other = PRODUCT.replace('a[1] * b[2] + a[3] * b[3]', 'a[1] * b[2] - a[3] * b[3]')
    donor = _matched(tmp_path, FLOATS + PRODUCT % '', 'turn')
    net = _linked(Net(tmp_path, FLOATS + other % 'static __inline__ ' + CALLER))
    assert _found(net, [donor])[1] == []


def test_a_function_that_clears_a_record_is_no_evidence(fitted, tmp_path, monkeypatch):  # noqa: F811
    _addresses(monkeypatch, clear=0x80003000)
    clear = '%svoid clear(s32 *p) {\n    p[0] = 0;\n    p[1] = 0;\n    p[2] = 0;\n    p[3] = 1;\n}\n'
    donor = _matched(tmp_path, HEAD + clear % '', 'clear')
    net = _linked(Net(tmp_path, HEAD + clear % 'static __inline__ ' + 'void f(s32 *p) {\n    clear(p);\n    play(1);\n}\n'))
    assert _found(net, [donor])[1] == []


def test_the_body_is_offered_in_place_with_one_set_of_locals():
    source = ('static __inline__ void twice_inline(s32 *p, s32 by) {\n    s32 k;\n\n    k = play(by);\n    p[0] = k * by;\n}\n'
              'void f(s32 *a, s32 *b) {\n    twice_inline(a, 3);\n    twice_inline(b, a[1] + 1);\n}\n')
    made = twin_calls.pasted(source, 'twice', 'f')
    assert 'twice_inline' not in made and made.count('s32 k;') == 1, made
    assert 'k = play(3);' in made and 'a[0] = k * 3;' in made and 'k = play((a[1] + 1));' in made and 'b[0] = k * (a[1] + 1);' in made, made
    # a parameter the body sets, or a local that shares a name with the caller's, can't be written that way
    assert twin_calls.pasted(source.replace('p[0] = k * by;', 'by = k;'), 'twice', 'f') is None
    assert twin_calls.pasted(source.replace('void f(s32 *a, s32 *b) {', 'void f(s32 *a, s32 *b) {\n    s32 k;'), 'twice', 'f') is None
    assert twin_calls.pasted(source.replace('s32 k;\n\n', 's32 k = 2;\n\n'), 'twice', 'f') is None


def test_what_nothing_reads_is_swept_and_a_call_stays():
    source = ('void f(s32 *p) {\n    s32 a;\n    s32 b;\n    s32 c;\n    s32 sp10[2];\n\n    a = p[0];\n    b = a + 1;\n    c = play(2);\n'
              '    sp10[0] = b;\n    if (p[1] != 0) {\n        b = 4;\n    }\n    p[2] = 1;\n}\n')
    assert twin_calls.swept(source, 'f') == 'void f(s32 *p) {\n    s32 c;\n\n    c = play(2);\n    p[2] = 1;\n}\n'
    assert 'sp10[0] = b;' in twin_calls.swept(source, 'f', ['sp10'])


def test_words_of_the_frame_become_elements_of_one_local():
    source = ('void f(void) {\n    f32 sp10;\n    f32 sp14[3];\n    s32 sp30;\n\n    sp10 = 1.0f;\n    sp14[1] = sp10;\n'
              '    M2C_FIELD(&sp10, f32 *, 8) = 2.0f;\n    show(&sp10);\n    sp30 = 3;\n}\n')
    made = twin_calls.furnished(source, 'f', [twin_calls.Room(0x10, 16, 'f32')])
    assert 'f32 inlinedFrame10[4];' in made and 'sp10' not in made and 'sp14' not in made and 'sp30 = 3;' in made, made
    assert 'inlinedFrame10[0] = 1.0f;' in made and 'inlinedFrame10[2] = inlinedFrame10[0];' in made and 'show(inlinedFrame10);' in made, made


def test_parameters_m2c_left_out_come_back_in_their_places():
    assert twin_calls.whole('void f(s32 *arg1, s32 arg3) {\n}\n', 'f') == 'void f(s32 arg0, s32 *arg1, s32 arg2, s32 arg3) {\n}\n'
    kept = 'void f(s32 *arg0, s32 arg1) {\n}\n'
    assert twin_calls.whole(kept, 'f') == kept


def test_whole_expressions_are_kept_only_where_they_are_asked_for():
    words = [0x00851021] + [0x00451026, 0x00441021] * 15 + [0xACC20000, 0x03E00008, 0]  # addu v0,a0,a1; (xor v0,v0,a1; addu v0,v0,a0)...; sw v0,0(a2)
    assert 'def' in repr(Flow(words, {}).stores[31][3]) and 'def' not in repr(twin_stores.Deep(words, {}).stores[31][3])


def test_the_autopilot_keeps_the_calls_when_they_come_closer_than_the_saved_c_alone(monkeypatch):
    seen, run = lane(monkeypatch, near(), best=100)
    seen.fn['best_source'] = 'void f(void) {}'
    monkeypatch.setattr(twin_fit_autopilot, '_look_alikes', lambda *a: False)
    called, starts = 'void f(void) { turn_inline(); }', []

    def fit(self, sources, fallback='', of=''):
        starts.append(sources)
        body = near(50 if called in sources else score)
        body.source = sources[0]
        return body
    monkeypatch.setattr(twin_adapt.Fit, 'run', fit)
    donor = {'id': 7, 'name': 'turn', 'matched_source': 'void turn(void) {}'}
    monkeypatch.setattr(twin_stores, 'candidates', lambda *a: [donor])
    monkeypatch.setattr(twin_stores, 'copies', lambda *a: [SimpleNamespace(name='turn')])
    monkeypatch.setattr(twin_calls, 'sources', lambda *a: [called])
    for score, kept in ((70, called), (40, 'void f(void) {}')):
        assert run() is False and seen.recorded[-1][0] == 50 and kept in seen.recorded[-1][1]
        seen.fn['best_score'], seen.recorded[:] = 100, []
        tried = len(starts)
        assert run() is False and len(starts) == tried  # (not again while nothing changed)
        monkeypatch.setattr(twin_stores, 'candidates', lambda *a: [donor, {**donor, 'id': 8}])
    # (another function was matched, so the second round ran)
    monkeypatch.setattr(twin_stores, 'candidates', lambda *a: [donor])
    monkeypatch.setattr(twin_calls, 'sources', lambda *a: [].index(0))
    assert run() is False and 'void f(void) {}' in seen.recorded[-1][1]  # (C the step can't read costs only the step)


def test_the_donors_step_takes_its_own_threshold(monkeypatch):
    kinds = [(k, k) for k in range(40)]
    monkeypatch.setattr(twin_inlined, 'core', lambda words: kinds)
    shared, other = twin_inlined._runs(range(12)), twin_inlined._runs(range(100, 124))  # (8 of its 28 runs)
    monkeypatch.setattr(twin_inlined, '_indexed', lambda *a: {2: [*shared, *other]})
    row = {'id': 2, 'matched_source': 'x', 'target': b'x'}
    net = SimpleNamespace(project_store=lambda pid: SimpleNamespace(one=lambda sql, *a: row))
    proj, fn = {'id': 1, 'big_endian': 1}, {'id': 1}
    assert twin_inlined.donors(net, proj, fn, []) == [] and twin_inlined.donors(net, proj, fn, [], .2, 4) == [row]


def test_a_store_is_known_by_the_frame_word_the_parameter_or_the_global_it_goes_to():
    code = 'void f(s32 *arg0) {\n    s32 sp10[2];\n    s32 D_L;\n    sp10[1] = 1;\n    arg0[2] = 2;\n    D_A = 3;\n    D_L = 4;\n    M2C_FIELD(arg0, s16 *, 6) = 5;\n}\n'
    lines = twin_calls.Lines(code, (0, len(code)), {'arg0': (('param', 0), 's32 *')}, {'D_A': 0x80100000, 'D_L': 0x80100004}.get)
    assert dict(lines.stored()) == {('frame', 0x14): [3], (('param', 0), 8): [4], (None, 0x80100000): [5], (('param', 0), 6): [7]}


def test_a_loop_that_copies_a_block_is_no_evidence(fitted, tmp_path, monkeypatch):  # noqa: F811
    _addresses(monkeypatch, move=0x80003000)
    move = '%svoid move(s32 *to, s32 *from) {\n    s32 *end;\n    end = from + 64;\n    do {\n        to[0] = from[0];\n        to[1] = from[1];\n' \
           '        to[2] = from[2];\n        to[3] = from[3];\n        from += 4;\n        to += 4;\n    } while (from != end);\n}\n'
    donor = _matched(tmp_path, HEAD + move % '', 'move')
    net = _linked(Net(tmp_path, HEAD + move.replace('64', '16') % 'static __inline__ ' + 'void f(s32 *p, s32 *q) {\n    move(p, q);\n    play(1);\n}\n'))
    assert _found(net, [donor])[1] == []


def test_the_copy_s_c_is_written_with_numbers_and_without_fences(monkeypatch):
    source = ('extern f32 One;\nvoid turn(f32 *m) {\n    f32 s; f32 zero;\n    f32 one;\n\n    one = 1.0f; do { s = m[1];\n    m[0] = one; } while (0); zero = 0.0f; m[2] = zero;\n'
              '    m[3] = zero; do { } while (0);\n    do { if (s < zero) { break; } m[4] = s; } while (0);\n}\n')
    monkeypatch.setattr(twin_inlined, 'constants', lambda source, *a: source)
    copy = SimpleNamespace(name='turn', donor={'matched_source': source}, theirs=SimpleNamespace(flow=None), side=SimpleNamespace(flow=None), pairs={0: 0})
    made = twin_calls.literal(SimpleNamespace(read=None, syms=None, big=True), [copy])
    assert 'm[0] = 1.0f;' in made and 'm[2] = 0.0f;' in made and 'm[3] = 0.0f;' in made and 's < 0.0f' in made, made
    assert not re.search(r'\bone\b|\bzero\b', made) and 'f32 s;' in made, made
    assert made.count('while (0)') == 1 and 'break;' in made, made  # (a block that is left early stays one)
