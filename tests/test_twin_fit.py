"""A look-alike's C fitted to the target by the compiler's own output (app/twin_adapt.py, twin_evidence.py) and its autopilot lane."""
import json
import re
from dataclasses import replace
from types import SimpleNamespace

import pytest

from decompnet import scoring, toolchains
from decompnet.app import (
    twin_adapt,
    twin_drafts,
    twin_elsewhere,
    twin_evidence,
    twin_fit_autopilot,
    twin_inlined,
    twin_packets,
    twin_shapes,
    twin_statements,
    twin_unset,
)
from decompnet.arch import mips_values
from decompnet.compiler import compile_source
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config
from decompnet.rom.symbols import Symbol, SymbolTable
from tests.test_overlay_drafts import network  # noqa: F401

KMC = {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-G0', '-mips3', '-mgp32', '-mfp32', '-O2']}
ADDRESSES = {'D_A': 0x80100000, 'D_B': 0x80100010, 'D_C': 0x80100020, 'play': 0x80002000, 'stop': 0x80002100, 'wait': 0x80002200}


class Net:
    """The judge's calls the fit makes, over the real compiler and an invented game's symbols."""

    def __init__(self, root, truth, name='f'):
        self.root, self.compiled = root, 0
        self.table = SymbolTable([Symbol(n, a, 4, 'func' if n[0] != 'D' else 'object') for n, a in ADDRESSES.items()])
        self.proj = {'id': 1, 'slug': 'p', 'arch': 'mips', 'big_endian': 1, 'config': json.dumps({'compiler': KMC})}
        self.fn = {'id': 1, 'name': name, 'unit': 'u', 'vram': 0x80001000, 'size': 0, 'rom_offset': 0x1000}
        result = self._compile(self.proj, '', truth, self.fn)
        assert result.ok, result.log
        self.truth = extract_function(result.obj, name)
        relocs = []
        for r in self.truth.relocs:
            low = twin_evidence._low(r.addend & 0xffff) if r.type == mips_values.LO16 else 0
            if r.symbol == name:  # (a jump inside the body)
                low = self.fn['vram'] + ((int.from_bytes(self.truth.code[r.offset:r.offset + 4], 'big') & 0x3ffffff) << 2)
            relocs.append([r.offset, r.type, ADDRESSES.get(r.symbol, 0) + low])
        self.fn.update(target=self.truth.code, relocs=json.dumps(relocs), size=len(self.truth.code))
        self.compiled = 0

    def cfg(self, proj):
        return json.loads(proj['config'])

    def symbols(self, project_id):
        return self.table

    def reader(self, proj, fn):
        return lambda address, size: b'\0' * size

    def _compile(self, proj, header, source, fn=None):
        self.compiled += 1
        own = twin_fit_autopilot._settings(self, proj, fn)
        return compile_source(compiler_config(self.root, {'compiler': own}), header, source)

    def _evaluate(self, fn, proj, obj):
        return extract_function(obj, fn['name']), None, []

    def _target_obj(self, fn, proj):
        return self.truth


@pytest.fixture
def fitted(tmp_path):
    if not toolchains.installed(KMC['toolchain']):
        pytest.skip('needs gcc-2.7.2-kmc')

    def fit(donor, truth, **kw):
        net = Net(tmp_path, truth)
        made = twin_adapt.Fit(net, net.proj, net.fn, '', **kw)
        return made, made.run([donor])
    return fit


HEAD = 'typedef int s32; typedef short s16; typedef unsigned char u8;\nextern s32 D_A, D_B, D_C;\nvoid play(s32); void stop(s32); void wait(s32);\n'
RECORD = 'typedef struct { char pad0[0x10]; s32 speed; s32 turn; } Car;\n'


def test_members_move_to_the_offsets_the_target_reads(fitted):
    donor = HEAD + RECORD + 's32 f(Car *car) {\n    car->turn = car->speed + 1;\n    return car->turn;\n}\n'
    truth = HEAD + RECORD.replace('0x10', '0x24') + 's32 f(Car *car) {\n    car->turn = car->speed + 1;\n    return car->turn;\n}\n'
    fit, body = fitted(donor, truth)
    assert body.exact and body.score == 0, fit.log
    assert '[0x24];' in body.source and 'pad0[0x10]' not in body.source and 'car->speed + 1' in body.source


def test_a_constant_is_changed_where_it_is_used_not_wherever_it_is_written(fitted):
    text = HEAD + 'void f(s32 *p) {\n    p[4] = %s;\n    p[5] = %s;\n    play(%s);\n}\n'
    fit, body = fitted(text % (300, 300, 300), text % (300, 450, 500))
    assert body.exact, fit.log


def test_a_global_used_twice_for_two_things_gets_a_name_per_use(fitted):
    text = HEAD + 'void f(void) {\n    play(%s);\n    D_C = %s;\n}\n'
    fit, body = fitted(text % ('D_A', 'D_A'), text % ('D_B', 'D_A'))
    assert body.exact and 'play(D_B)' in body.source and 'D_C = D_A' in body.source, fit.log


@pytest.mark.parametrize('donor, truth', [
    ('    play(p[0]);\n    p[3] = 7;\n    stop(p[1]);\n', '    play(p[0]);\n    stop(p[1]);\n'),
    ('    play(p[0]);\n    stop(p[1]);\n', '    play(p[0]);\n    stop(p[1]);\n    wait(5);\n'),
    ('    play(p[0]);\n    p[3] = 7;\n', '    play(p[0]);\n    p[3] = 0;\n'),
    ('    play(1);\n    stop(p[1]);\n', '    play(0);\n    stop(p[1]);\n'),
])
def test_a_statement_or_value_of_only_one_of_them_is_dropped_added_or_changed(fitted, donor, truth):
    text = HEAD + 'void f(s32 *p) {\n%s}\n'
    fit, body = fitted(text % donor, text % truth)
    assert body.exact, (fit.log, body.source)


@pytest.mark.parametrize('donor, truth', [
    ('    play(1);\n    t = p[1] - p[2];\n    p[4] = t;\n    stop((t << 16) >> 17);\n', '    play(1);\n    p[4] = 0;\n    stop(3);\n'),
    ('    t = p[1] * p[2];\n    if (p[0]) {\n        play(t);\n    }\n    stop(5);\n', '    if (p[0]) {\n        play(p[3]);\n    }\n    stop(5);\n'),
])
def test_a_local_still_read_keeps_the_statement_that_sets_it(fitted, donor, truth):
    """Dropping it scored lower each time (279 and 200), and the fit stopped there with C that reads a local nothing set."""
    text = HEAD + 'void f(s32 *p) {\n    s32 t;\n%s}\n'
    fit, body = fitted(text % donor, text % truth)
    assert body.exact and not twin_unset.unset(body.source, 'f'), (fit.log, body.source)


def test_statements_are_dropped_together_without_the_one_a_local_needs():
    source = 'void f(s32 *p) {\n    s32 t;\n    s32 u;\n    t = p[1];\n    u = 1;\n    u = 2;\n    p[2] = 7;\n    play(t + u);\n}\n'
    def edits(*lines):
        return [(source.index(line), source.index(line) + len(line), '') for line in lines]
    fit = SimpleNamespace(fn={'name': 'f'}, unset=frozenset())
    def kept(*lines):
        return twin_adapt.Fit._droppable(fit, source, edits(*lines))
    assert kept('t = p[1];', 'u = 1;', 'p[2] = 7;') == edits('u = 1;', 'p[2] = 7;')
    assert kept('u = 1;', 'u = 2;', 'p[2] = 7;') == edits('u = 2;', 'p[2] = 7;')  # (one of the two can go, not both)
    assert kept('t = p[1];', 'play(t + u);') == edits('t = p[1];', 'play(t + u);')
    fit.unset = frozenset({('t',)})
    assert kept('t = p[1];') == edits('t = p[1];')


def test_a_start_made_from_other_c_has_not_lost_its_locals(fitted):
    text = HEAD + 'void f(s32 *p) {\n    s32 t;\n%s    play(t);\n}\n'
    whole = text % '    t = p[1];\n'
    fit, _ = fitted(whole, whole)
    assert fit.run([text % ''], of=whole) is None
    fit.floor = {}  # (a run of its own: the first kept the read of p[1] that `whole` makes)
    assert fit.run([text % '']) is not None
    assert fit.run([text % ''], of=text % '') is not None  # (it read that local unset before)


@pytest.mark.parametrize('body, found', [
    ('s32 a; play(a);', {('a',)}),
    ('s32 a = 1, b; play(a + b);', {('b',)}),
    ('s32 a; if (a == 2) { a += 1; }', {('a',)}),
    ('s32 a; wait((s32) &a); play(a);', set()),
    ('s32 a, b; b = 6; play(b & a);', {('a',)}),
    ('s32 a; asm("li %0, 1" : "=r"(a)); play(a);', set()),
    ('s32 a[4]; a[0] = 1; play(a[0] + a[0x1]);', {('a', 1)}),
    ('s32 a[4]; a[D_A] = 1; play(a[1]);', set()),
    ('s32 a[4]; wait((s32) a); play(a[1]);', set()),
    ('s32 a[2] = { 1, 2 }; play(a[1]);', set()),
    ('Car a; a.speed = 1; play(a.speed + a.turn);', {('a', 'turn')}),
    ('Car a, b; b = *p; a = b; play(a.turn);', set()),
    ('Car *a; a->speed = 1;', {('a',)}),
    ('extern s32 a; play(a); play(p->turn);', set()),
])
def test_the_locals_nothing_sets(body, found):
    assert twin_unset.unset(HEAD + RECORD + 'void f(Car *p) {\n    ' + body + '\n}\n', 'f') == found


def test_a_long_comment_in_a_statement_is_read_at_once():
    """Comments are read as blanks, and a run of n blanks before what is no name took 2^n steps: a process of its own,
    since a regular expression that never ends can't be interrupted."""
    import subprocess
    import sys
    source = 'void f(s32 *p) {\n    s32 t;\n    t /* ' + 'what the original did here, as far as anyone knows ' * 40 + '*/ = p[0];\n    p[1] = t;\n}\n'
    run = subprocess.run([sys.executable, '-c', 'import sys; from decompnet.app import twin_unset; '
                          'print(sorted(twin_unset.declared(sys.argv[1], "f")), twin_unset.unset(sys.argv[1], "f"))', source],
                         capture_output=True, text=True, timeout=60)
    assert run.stdout.strip() == "['t'] set()", run.stderr


@pytest.mark.parametrize('text, names', [('s32 a', 'a'), ('u8 *p', 'p'), ('Car * const  *q', '* const  *q'), ('char const * volatile r[2]', 'r[2]'),
                                         ('unsigned int *a, b = 2', 'a, b = 2'), ('a = b', None), ('return x', None)])
def test_declarations_are_still_told_from_statements(text, names):
    m = twin_unset.DECLARED.match(text)
    assert (m and m[2].strip().endswith(names)) if names else m is None


CAR = 'typedef struct { s32 id; float x, y, w, h; s32 mode; s32 hits; char rest[0x20]; } Car;\n'


@pytest.mark.parametrize('donor, truth', [
    # a statement more, computed from what the C has names for
    ('    car->id = n;\n    play(car->id);\n', '    car->id = n;\n    car->hits = car->mode + n * 3;\n    play(car->id);\n'),
    # under a guard of its own
    ('    play(car->id);\n    stop(n);\n', '    play(car->id);\n    if (car->mode != 0) {\n        car->hits = n;\n    }\n    stop(n);\n'),
    # a guard with one test more
    ('    if (n == 0) {\n        play(1);\n    }\n    stop(n);\n', '    if (n == 0 || car->mode == 4) {\n        play(1);\n    }\n    stop(n);\n'),
    # another expression in a statement both have
    ('    car->hits = car->mode + n;\n    play(n);\n', '    car->hits = car->mode - car->id;\n    play(n);\n'),
])
def test_what_the_target_computes_and_the_look_alike_does_not_is_written_with_its_names(fitted, donor, truth):
    text = HEAD + CAR + 'void f(Car *car, s32 n) {\n%s}\n'
    fit, body = fitted(text % donor, text % truth)
    assert body.exact, (fit.log, body.source)


def test_a_parameter_only_the_target_has_is_added(fitted):
    text = HEAD + CAR + 'void f(Car *car%s) {\n    car->id = %s;\n    play(2);\n}\n'
    fit, body = fitted(text % ('', '5'), text % (', s32 id', 'id'))
    assert body.exact, (fit.log, body.source)


def test_a_result_only_the_target_returns_is_returned(fitted):
    text = HEAD + CAR + '%s f(Car *car) {\n    car->id = 5;\n    car->hits = 0;\n%s}\n'
    fit, body = fitted(text % ('void', ''), text % ('s32', '    return car->mode;\n'))
    assert body.exact, (fit.log, body.source)


def test_a_file_built_with_debug_information_is_tried_when_the_rounds_stop_helping(tmp_path):
    if not toolchains.installed(KMC['toolchain']):
        pytest.skip('needs gcc-2.7.2-kmc')
    source = HEAD + CAR + 'void f(Car *car, s32 n) {\n    if (car->id) {\n        car->mode = n / car->hits;\n    }\n    play(car->mode);\n}\n'
    net = Net(tmp_path, source)
    debug = {**KMC, 'flags': [*KMC['flags'], '-g']}
    built = compile_source(compiler_config(tmp_path, {'compiler': debug}), '', source)
    net.truth = extract_function(built.obj, 'f')
    if net.truth.code == net.fn['target']:
        pytest.skip('this body is the same code with -g')
    net.fn.update(target=net.truth.code, size=len(net.truth.code),
                  relocs=json.dumps([[r.offset, r.type, ADDRESSES.get(r.symbol, 0)] for r in net.truth.relocs]))
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    body = fit.run([source])
    assert body.exact and fit.settings == debug, fit.log


WAYS = CAR + '''s32 find(s32); void copy(Car *, s32);
void f(Car *car, s32 n) {
    s32 got;
    switch (n) {
    case 1:
        got = find(1);
        if (got == 0) {
            %s
            return;
        }
        copy(car, got);
        break;
    case 2:
        got = find(2);
        if (got == 0) {
            %s
            return;
        }
        copy(car, got + 1);
        break;
    default:
        play(n);
        break;
    }
    if (find(3) == 0) {
        %s
        return;
    }
    car->hits = 3;
}
'''


@pytest.mark.parametrize('donor, truth', [
    (('car->hits = 1;', 'car->hits = 1;', 'car->hits = 1;'), ('car->hits = 0;', 'car->hits = 0;', 'car->hits = 1;')),
    (('', '', ''), ('car->hits = 0;', 'car->hits = 0;', 'car->hits = 0;')),
    (('car->hits = 1;', 'car->hits = 2;', 'car->hits = 1;'), ('car->hits = 2;', 'car->hits = 1;', 'car->hits = 0;')),
])
def test_what_each_way_out_stores_is_read_along_its_path(fitted, donor, truth):
    fit, body = fitted(HEAD + WAYS % donor, HEAD + WAYS % truth)
    assert body.exact, (fit.log, body.source)


def test_a_test_turned_round_leaves_on_the_other_side(fitted):
    text = HEAD + CAR + 's32 find(s32);\nvoid f(Car *car, s32 n) {\n    if (find(n) %s 0) {\n        car->hits = %s;\n        return;\n    }\n    car->mode = find(4);\n    play(n);\n}\n'
    fit, body = fitted(text % ('!=', 0), text % ('==', 1))
    assert body.exact, (fit.log, body.source)


def test_a_call_to_something_else_in_its_place_is_written_from_the_registers(fitted, monkeypatch):
    monkeypatch.setitem(ADDRESSES, 'D_T', 0x80300000)
    monkeypatch.setitem(ADDRESSES, 'show', 0x80002300)
    text = HEAD + 'extern unsigned char D_T[][0x230]; void show(char *, char *);\nvoid f(s32 n) {\n    char text[0x40];\n    play(n);\n    %s\n    show(text, text);\n}\n'
    fit, body = fitted(text % 'wait(D_A);', text % 'show(text, &D_T[D_A][D_B * 0x5C] + 2);')
    assert body.exact, (fit.log, body.source)


def test_a_text_the_target_passes_replaces_the_look_alike_s(fitted, monkeypatch):
    monkeypatch.setattr(twin_adapt.Fit, 'read_text', lambda self, address: '"two"')
    monkeypatch.setitem(ADDRESSES, '.rodata', 0x80200000)
    text = HEAD + CAR + 's32 load(char *);\nvoid f(Car *car) {\n    car->id = load("one");\n    car->mode = load(%s);\n}\n'
    fit, body = fitted((text % '"one"').replace('"one"', '"six"', 1), text % '"one"')
    assert body.source.count('load("two")') == 2


def test_a_guarded_way_out_and_the_rest_of_a_case_change_places():
    source = 'void f(int n) {\n    switch (n) {\n    case 1:\n        if (g("(") == 0) {\n            h(0);\n            return;\n        }\n        h(1);\n        break;\n    }\n}\n'
    [turned] = twin_statements.turned(source, 'f')
    assert re.sub(r'\s+', ' ', turned).count('if (g("(") != 0) { h(1); break; } h(0); return; }') == 1
    assert twin_statements.opposite('a->b == 0') == 'a->b != 0' and twin_statements.opposite('a && b') == '!(a && b)'


def test_a_new_parameter_goes_where_its_type_fits_the_registers(fitted):
    text = HEAD + CAR + 'void f(Car *car, float w%s) {\n    car->id = %s;\n    car->w = w;\n    play(2);\n}\n'
    fit, body = fitted(text % ('', '5'), text.replace('Car *car, ', 'Car *car, s32 id, ') % ('', 'id'))
    assert body.exact, (fit.log, body.source)


def test_two_float_zeros_stored_from_a_register_are_one_chained_assignment(fitted):
    text = HEAD + CAR + 'void f(Car *car) {\n%s    play(2);\n}\n'
    fit, body = fitted(text % '    car->x = 0.0f;\n    car->y = 0.0f;\n', text % '    car->x = car->y = 0.0f;\n')
    assert body.exact, (fit.log, body.source)


def test_members_declared_together_are_told_apart():
    assert twin_statements.one_name_each('typedef struct { float x, y; int *p, n; } V;\nint a, b;') .count('float') == 2


def test_stores_line_up_by_how_far_their_members_moved():
    def stores(*offsets):
        return [(k, ((4, False), 'p', at, ('int', 0))) for k, at in enumerate(offsets)]
    assert twin_statements._lined_up(stores(0, 4, 8, 12), stores(0, 4, 0x10, 0x14)) == [(0, 0), (1, 1), (2, 2), (3, 3)]
    # one the look-alike hasn't is left out, not paired with its neighbour's
    assert twin_statements._lined_up(stores(0, 4, 12, 16), stores(0, 4, 8, 12, 16)) == [(0, 0), (1, 1), (2, 3), (3, 4)]


def test_the_compiles_are_bounded_and_the_closest_source_is_kept(fitted):
    text = HEAD + 'void f(s32 *p) {\n    p[4] = %s;\n    play(%s);\n    stop(p[%s] * %s);\n}\n'
    fit, body = fitted(text % (300, 300, 2, 3), text % (301, 5000, 7, 11), budget=3)
    assert fit.spent <= 3 + 9 + 9 and fit.net.compiled == fit.spent  # (lined up one way, the other, and the other from the first's best)
    assert body is not None and body.score == min(score for _, score in fit.log)


def test_a_scale_that_builds_a_shift_is_changed_on_its_line(fitted):
    text = HEAD + 'void f(s32 i, s32 n) {\n    play(i * %s);\n    stop(n);\n}\n'
    fit, body = fitted(text % 32, text % 64)
    assert body.exact and 'i * 64' in body.source, fit.log


def test_a_member_behind_a_pointer_the_loop_moved_is_found_by_the_line_that_names_it():
    source = 'typedef int s32;\ntypedef struct { s32 flags; s32 pad; s32 id; s32 last; } Slot;\ns32 f(Slot *e) {\n    e->last = 0;\n    return e->id;\n}\n'
    load, moved = 0x8C62FFFC, 0x8C620000                    # lw $v0,-4($v1), lw $v0,0($v1): the id, off a pointer to `last`
    store = 0xAC600000                                      # sw $zero,0($v1)
    body = twin_evidence.Body(source, [store, load], {}, pairs={0: 0, 1: 1})
    target = twin_evidence.Body('', [store, moved], {})
    sizes = [([(0, 4), (4, 4), (8, 4), (16, 4)], 20)]
    out = twin_evidence.named_members(body, target, {0: 4, 1: 5}, lambda text, items: sizes)
    assert re.search(r'char pad_0\[0xC\];\s*s32 id;\s*s32 last;', out), out


def test_an_octal_number_in_the_look_alike_s_c_is_left_alone(fitted):
    text = HEAD + 'void f(s32 *p) {\n    p[4] = 07;\n    play(%s);\n    stop(p[%s]);\n}\n'
    fit, body = fitted(text % (300, 2), text % (301, 9))
    assert body.exact and 'p[4] = 07' in body.source, fit.log


def test_a_stop_ends_the_fit(fitted):
    fit, body = fitted(HEAD + 'void f(void) { play(1); }\n', HEAD + 'void f(void) { play(2); }\n', stop=SimpleNamespace(is_set=lambda: True))
    assert body is None and fit.spent == 0


def test_values_stored_and_passed_are_read_through_registers():
    code = [0x24020007, 0xAC820010, 0xA4800004, 0x0C000000, 0x24050003, 0xAC820014]
    #       li $v0,7     sw $v0,16($a0)  sh $zero,4($a0)  jal    li $a1,3    sw $v0,20($a0)
    stores, calls = mips_values.read(code, {3: (4, 'play', 0)})
    assert stores[1][:4] == (4, ('int', 7), 4, 16) and stores[2][:4] == (2, ('int', 0), 4, 4)
    assert calls[3][1] == ('int', 3)            # the delay slot's argument is this call's
    assert stores[5][1] is None                 # the call may have changed $v0


def test_a_label_ends_what_is_known():
    code = [0x24020007, 0x10800001, 0, 0xAC820010]  # li $v0,7; beqz $a0,+1; nop; sw $v0,16($a0)
    assert mips_values.read(code, {})[0][3][1] is None


def test_statements_get_lines_of_their_own_and_for_headers_stay_whole():
    source = 'void f(int *p) { int i; for (i = 0; i < 4; i++) { p[i] = 0; p[1] = 2; } do { p++; } while (*p); }\n'
    split = twin_evidence.one_per_line(source, 'f')
    assert 'for (i = 0; i < 4; i++) {\n' in split and 'p[i] = 0;\n' in split and '} while (*p);' in split
    assert split.replace('\n', '').replace(' ', '') == source.replace('\n', '').replace(' ', '')


def test_a_look_alike_from_another_file_brings_the_types_only_its_header_declares():
    theirs = 'typedef int s32;\ntypedef struct { s32 a; } Part;\ntypedef struct { Part *part; } Car;\ntypedef struct { s32 b; } Other;\n'
    types = twin_drafts.needed_types('void f(Car *car) {}', theirs, 'typedef int s32;\n', {}, SymbolTable([]))
    assert types.index('Part;') < types.index('Car;') and 'Other' not in types and 'int s32' not in types
    assert twin_drafts.needed_types('void f(Car *car) {}', theirs, theirs, {}, SymbolTable([])) == ''


def test_the_look_alike_s_description_is_left_behind():
    source = 'extern int D_A; /* a table */\n/* Opens the left door. */\nvoid f(void) {\n    D_A = 1; /* open */\n}\n'
    left = twin_evidence.undescribed(source, 'f')
    assert 'left door' not in left and 'a table' in left and '/* open */' in left


# ------------------------------------------------------------------ the autopilot lane

class Store:
    def __init__(self, fn):
        self.fn, self.settings = fn, {}

    def one(self, sql, *args):
        if 'settings' in sql:
            return {'value': self.settings[args[0]]} if args[0] in self.settings else None
        return self.fn


def lane(monkeypatch, body, *, best=100, judged=50, own=KMC, donor=KMC, stop=False):
    fn = {'id': 1, 'name': 'f', 'unit': 'u', 'vram': 0x80001000, 'target': b'\0' * 16, 'relocs': '[]', 'status': 'open',
          'best_score': best, 'best_source': None, 'size': 16, 'rom_offset': 0}
    look = {'id': 2, 'name': 'g', 'unit': 'u', 'vram': 0x80002000, 'matched_source': 'void g(void) {}', 'rom_offset': 16}
    seen = SimpleNamespace(fits=[], recorded=[], quietly=[], fn=fn)
    store = Store(fn)

    class Fit:
        spent = 1

        def __init__(self, net, proj, fn, header, settings=None, stop=None):
            self.settings = settings
            seen.fits.append(settings)

        def run(self, starts, fallback='', of=''):
            return body
    result = SimpleNamespace(ok=True, obj=b'o')
    net = SimpleNamespace(
        cfg=lambda proj: {'compiler': own}, _context=lambda pid, unit: {'header': '', 'version': 1},
        project_store=lambda pid: store, autopilots={'p': {'stop': SimpleNamespace(is_set=lambda: stop)}},
        _compile=lambda *a: result, _evaluate=lambda *a: (object(), judged == 0, []), _target_obj=lambda *a: None,
        _record=lambda fn, agent, score, source, version, **kw: seen.recorded.append((score, source, kw['matched'])),
        try_quietly=lambda agent, proj, fn, source, **kw: seen.quietly.append((json.loads(proj['config']), kw)) or {'matched': True})
    monkeypatch.setattr(twin_fit_autopilot, '_settings', lambda n, p, f: own if f is fn else donor)
    monkeypatch.setattr(twin_adapt, 'Fit', Fit)
    monkeypatch.setattr(twin_fit_autopilot, '_loses', lambda *a: False)  # (its own tests: test_twin_fit_stores.py)
    monkeypatch.setattr(twin_drafts, 'look_alikes', lambda *a, **kw: [(look, .8, ['void f(void) {}'], '')])
    monkeypatch.setattr(twin_shapes, 'donors', lambda *a: [])
    monkeypatch.setattr(twin_inlined, 'donors', lambda *a: [])
    monkeypatch.setattr(twin_packets, 'wanted', lambda *a: False)
    monkeypatch.setattr(twin_elsewhere, 'closest', lambda *a: [])
    monkeypatch.setattr(toolchains, 'installed', lambda t: True)
    monkeypatch.setattr(scoring, 'diff', lambda a, b: SimpleNamespace(score=judged, bytes_match=judged == 0))
    monkeypatch.setattr('decompnet.app.trial_bookkeeping.count', lambda s, sql, args, key, **kw: s.settings.update([args]))
    proj = {'id': 1, 'slug': 'p', 'arch': 'mips', 'big_endian': 1, 'config': json.dumps({'compiler': own})}
    return seen, lambda: twin_fit_autopilot.run(net, None, proj, fn)


def near(score=50):
    return twin_evidence.Body('void f(void) {}', [], {}, score=score, exact=not score)


def test_a_closer_fit_is_recorded_and_the_same_look_alikes_are_not_tried_again(monkeypatch):
    seen, run = lane(monkeypatch, near())
    assert run() is False and [r[0] for r in seen.recorded] == [50] and 'look-alike g (80% similar)' in seen.recorded[0][1]
    assert run() is False and len(seen.fits) == 1


def test_a_better_best_is_never_replaced(monkeypatch):
    seen, run = lane(monkeypatch, near(), best=40)
    assert run() is False and seen.fits and not seen.recorded


def test_an_exact_fit_under_the_donor_s_settings_publishes_them_for_this_function_only(monkeypatch):
    debug = {**KMC, 'flags': [*KMC['flags'], '-g']}
    seen, run = lane(monkeypatch, near(0), donor=debug)
    assert run() is True and seen.fits == [debug] and not seen.recorded
    [(config, kw)] = seen.quietly
    assert kw['exact_only'] and config['compiler'] == KMC and 'compiler_ranges' not in config
    [entry] = config['function_compilers'].values()
    assert entry['function'] == 'f' and entry['flags'][-1] == '-g'


def test_a_near_fit_under_the_donor_s_settings_is_judged_under_the_function_s_own(monkeypatch):
    seen, run = lane(monkeypatch, near(5), judged=70, donor={**KMC, 'flags': [*KMC['flags'], '-g']})
    assert run() is False and not seen.quietly
    [(score, source, matched)] = seen.recorded
    assert score == 70 and not matched and '5 with the settings that one is built with: gcc-2.7.2-kmc' in source


def test_a_stopped_pass_records_nothing_and_tries_again_later(monkeypatch):
    seen, run = lane(monkeypatch, near(), stop=True)
    assert run() is False and not seen.recorded
    assert run() is False and len(seen.fits) == 2


def test_the_setting_turns_it_off(monkeypatch):
    seen, run = lane(monkeypatch, near(), own={**KMC})
    monkeypatch.setattr(twin_drafts, 'enabled', lambda cfg: False)
    assert run() is False and not seen.fits


def test_the_autopilot_s_saved_source_pass_fits_look_alikes(network, monkeypatch):  # noqa: F811
    net, proj, fn = network
    agent, _ = net.local_agent('autopilot')
    calls = []
    monkeypatch.setattr('decompnet.app.return_repair_autopilot.run', lambda *a: False)
    monkeypatch.setattr(twin_fit_autopilot, 'run', lambda n, a, p, f: calls.append(f['name']) or True)
    assert net._autopilot_repair_one(agent, proj, fn['id']) == 'match' and calls == [fn['name']]
    assert not net.store.one('SELECT 1 FROM claims WHERE function_id=?', fn['id'])


SAVED = HEAD + 'extern s32 D_B2[];\ntypedef struct { s32 a, b, c; s16 d; } Saved;\nvoid f(Saved *to) {\n%s}\n'
PLACES = [('to->a', 'D_A'), ('to->b', 'D_B'), ('to->c', 'D_C'), ('to->d', '*(s16 *) &D_B2[4]')]


def _code(net):
    fn = {**net.fn, 'target': net.truth.code, 'relocs': net.fn['relocs']}
    return (*twin_shapes._words(fn, True), fn['vram'])


def test_a_function_that_saves_what_its_neighbour_restores_starts_from_that_one_turned_round(fitted, tmp_path):
    save, load = (SAVED % ''.join(f'    {a if way else b} = {b if way else a};\n' for a, b in PLACES) for way in (True, False))
    one, other = _code(Net(tmp_path, save)), _code(Net(tmp_path, load))
    assert twin_shapes.is_mirror(one, other) and twin_shapes.is_mirror(other, one) and not twin_shapes.is_mirror(one, one)
    assert twin_shapes.mirrored(load, 'f') == save and twin_shapes.mirrored(save, 'f') == load
    assert twin_shapes.mirrored(HEAD + 'void f(void) { D_A = D_B; play(1); }', 'f') is None


WIDTH = """{0} f({0} x, {0} *whole) {{
    {0} up = (x > 0.0{1}) ? x : -x;
    if (up >= {2}) {{
        *whole = x;
        return 0.0{1};
    }}
    up = (up + {2}) - {2};
    if (x < up) {{
        up = up - 1.0{1};
    }}
    *whole = up;
    return x - up;
}}
"""


@pytest.mark.parametrize('way', ['wide', 'narrow'])
def test_the_same_routine_in_the_other_float_width_is_widened_with_the_target_s_constants(fitted, tmp_path, way):
    texts = {'narrow': WIDTH.format('float', 'f', '8388608.0f'), 'wide': WIDTH.format('double', '', '4503599627370496.0')}
    donor, truth = texts['narrow' if way == 'wide' else 'wide'], texts[way]
    codes = [_code(Net(tmp_path, text))[0] for text in (donor, truth)]
    assert twin_shapes.is_other_width(*codes) == way and twin_shapes.is_other_width(codes[0], codes[0]) is None
    assert twin_shapes.resized(donor, 'f', way, [float(2 ** (52 if way == 'wide' else 23)), 1.0]) == truth
    # Another number of constants than the C has says nothing about which is which: the C keeps its own.
    assert ('8388608.0' if way == 'wide' else '4503599627370496') .split('.')[0][:4] in twin_shapes.resized(donor, 'f', way, [1.0])


def test_constants_are_read_once_each_in_the_order_the_code_loads_them():
    lo = mips_values.LO16
    words = [0x3c0142c8, 0x44810000, 0x3c018000, 0xc4220010, 0xc4220010]  # lui/mtc1 100.0f; lwc1 twice
    data = {0x80000010: bytes.fromhex('4b000000')}
    refs = {3: (lo, 0x80000010, 0), 4: (lo, 0x80000010, 0)}
    assert twin_shapes._constants(words, refs, lambda a, n: data.get(a), False) == [100.0, 8388608.0]


def test_neighbours_are_offered_only_when_they_are_such_a_twin(fitted, tmp_path, monkeypatch):
    save, load = (SAVED % ''.join(f'    {a if way else b} = {b if way else a};\n' for a, b in PLACES) for way in (True, False))
    net, other = Net(tmp_path, save), Net(tmp_path, load)
    fn = {**net.fn, 'target': net.truth.code}
    row = {**other.fn, 'name': 'g', 'vram': fn['vram'] + 64, 'target': other.truth.code, 'status': 'matched',
           'matched_source': load.replace('void f(', 'void g(')}
    open_row, same = {**row, 'status': 'open'}, {**row, 'target': net.truth.code}
    rows = [open_row, same, row]
    net.fork_slug = lambda slug: False
    net.project_store = lambda pid: SimpleNamespace(all=lambda sql, *a: rows if 'vram>?' in sql else [])
    net._context = lambda *a: {'header': ''}
    monkeypatch.setattr(twin_drafts, 'needed_types', lambda *a: '')
    assert [(d['name'], sources) for d, _, sources, _ in twin_shapes.donors(net, net.proj, fn, '')] == [('g', [save])]
    monkeypatch.setattr(twin_shapes, 'is_mirror', lambda *a: [][0])
    assert twin_shapes.donors(net, net.proj, fn, '') == []  # (one its readers can't take apart costs only itself)


POINTS = """typedef struct { s16 x, y, z%s; } Point;
%s
s32 f(s32 n%s) {
    s32 k, sum = 0;
    for (k = 0; k < %s; k++) {
        play(k);
        sum += %s[k ^ n].x * n + %s[k ^ n].z;
    }
    return sum;
}
"""


def test_globals_of_the_look_alike_become_members_of_an_element_and_its_points_grow(fitted, monkeypatch):
    monkeypatch.setitem(ADDRESSES, 'D_T', 0x80300000)
    donor = HEAD + POINTS % ('', 'extern s32 D_A3;\nextern Point *D_B3;', '', 'D_A3', 'D_B3', 'D_B3')
    row = 'D_T[which].'
    truth = HEAD + POINTS % (', w', 'typedef struct { s32 count; Point *all; } List; extern List D_T[];', ', s16 which', row + 'count', row + 'all', row + 'all')
    fit, body = fitted(donor, truth)
    assert body.exact and {'records', 'strides'} <= {step for step, _ in fit.log}, (fit.log, body.source)


@pytest.mark.parametrize('pointer', [True, False])
def test_three_floats_and_a_pointer_to_them_are_exchanged(fitted, pointer):
    text = HEAD + 'typedef struct { f32 a[3]; f32 b[3]; } Pair;\nvoid f(Pair *to, s32 n, %s) {\n    play(n);\n    to->a[0] = %s;\n    to->a[1] = %s * 2.0f;\n    to->b[2] = %s;\n    stop(n);\n}\n'
    text = text.replace('typedef struct { f32 a', 'typedef float f32;\ntypedef struct { f32 a')
    apart, together = text % ('f32 x, f32 y, f32 z', 'x', 'y', 'z'), text % ('f32 *v', 'v[0]', 'v[1]', 'v[2]')
    fit, body = fitted(*((apart, together) if pointer else (together, apart)))
    assert body.exact and 'vectors' in [step for step, _ in fit.log], (fit.log, body.source)


def test_two_members_of_one_type_in_each_other_s_place(fitted):
    text = HEAD + 'typedef struct { s32 m[4]; s32 x; } Part;\ntypedef struct { s32 id; Part %s; Part %s; } Both;\nvoid f(Both *p, s32 n) {\n    p->one.x = p->two.x + n;\n    p->one.m[1] = 3;\n    p->two.m[2] = n;\n    play(p->two.m[0]);\n    p->one.m[3] = 4;\n}\n'
    fit, body = fitted(text % ('one', 'two'), text % ('two', 'one'))
    assert body.exact and 'exchanged' in [step for step, _ in fit.log], (fit.log, body.source)


def test_a_function_that_never_branches_is_written_from_the_target_alone(fitted):
    donor = HEAD + 'void f(s32 *p, s32 a, s32 b) {\n    s32 old = a + b;\n    p[0] = old;\n    p[1] = old;\n    p[2] = b;\n    p[7] = a * 3;\n}\n'
    truth = HEAD + 'void f(s32 *p, s32 a, s32 b) {\n    s32 sum = a - b;\n    s32 part = sum & 7;\n    p[5] = sum;\n    p[2] = part;\n    p[9] = part;\n    p[6] = sum * part;\n    p[1] = b ^ 5;\n}\n'
    fit, body = fitted(donor, truth)
    assert body.exact, (fit.log, body.source)


def test_a_frame_smaller_than_the_target_s_gets_an_unused_array(fitted):
    text = HEAD + 'void f(s32 n) {%s\n    play(n);\n    stop(n);\n}\n'
    fit, body = fitted(text % '', text % '\n    s32 room[6];')
    assert body.exact and 'int pad[6];' in body.source


def test_locals_and_stores_move_only_where_what_they_read_is_made():
    lines = ['    v0 = a;\n', '    v1 = v0 + 1;\n']
    assert not twin_statements._before_made(lines) and twin_statements._before_made(lines[::-1])
    assert twin_statements._touching([(0, 4), (4, 9), (12, 14), (20, 22), (22, 23)]) == [[(0, 4), (4, 9)], [(20, 22), (22, 23)]]


def test_float_registers_kept_for_the_caller_make_no_function_a_double_one():
    single = [0x46000000 | k for k in range(16)]  # add.s and the like
    saved = [0xf7b40010, *single]  # sdc1 $f20, 0x10($sp)
    assert twin_shapes.is_other_width(single, saved) is None


def test_a_result_the_look_alike_does_not_check_leaves_early(fitted):
    text = HEAD + CAR + 's32 find(s32);\nvoid f(Car *car, s32 n) {\n    s32 got;\n    play(n);\n    %s\n    play(got);\n    car->mode = got;\n    stop(n);\n}\n'
    fit, body = fitted(text % 'got = find(n);\n    find(4);', text % 'if (find(n) == 0) {\n        car->hits = 1;\n        return;\n    }\n    got = find(4);')
    assert body.exact and 'return;' in body.source, (fit.log, body.source)


def test_a_store_only_one_arm_makes_gets_its_else_if(fitted):
    text = HEAD + CAR + 'void f(Car *car, s32 n) {\n    play(n);\n    if (n > 5) {\n        car->id = 2;\n        play(4);\n    }%s\n    stop(n);\n}\n'
    fit, body = fitted(text % '', text % ' else if (n == 3) {\n        car->hits = 7;\n    }')
    assert body.exact, (fit.log, body.source)


def test_what_a_store_adds_to_is_written_in_the_c_s_words_for_its_place(fitted):
    text = HEAD + CAR + 'extern Car D_CARS[];\nvoid f(s32 n) {\n    n &= 0x7fffffff;\n    if (D_CARS[n].id != 0) {\n        D_CARS[n].mode = %s;\n    }\n}\n'
    fit, body = fitted(text % '0', text % 'D_CARS[n].mode | 8')
    assert body.exact and '= (D_CARS[n].mode) | 8;' in body.source, (fit.log, body.source)


def test_a_written_store_is_never_put_where_nothing_reaches_it(fitted):
    fit, body = fitted(*[HEAD + CAR + 'void f(Car *car, s32 n) {\n    switch (n) {\n    case 0:\n        car->id = 1;\n        play(1);\n        break;\n    case 1:\n'
                         '        car->mode = 2;\n' + more + '        play(3);\n        break;\n    }\n}\n' for more in ('', '        car->hits = 4;\n')])
    assert body.exact and not re.search(r'break;\s*[^\s}c]', body.source), body.source


FLOATS = 'typedef float f32;\nf32 roll(void); void put(s32, f32);\n'


def test_a_float_the_c_writes_twice_changes_as_the_one_number_it_is(fitted):
    text = HEAD + CAR + FLOATS + 'void f(Car *car) {\n    car->x = car->y * %s;\n    play(1);\n    car->w = car->h * %s + car->x;\n}\n'
    fit, body = fitted(text % ('0.33f', '0.33f'), text % ('0.11f', '0.11f'))
    assert body.exact and body.source.count('0.11f') == 2
    assert twin_evidence.numbers(replace(body, source=body.source.replace('0.11f', '3.0f', 1)), fit.target, None, shared=True) is None


def test_a_guard_goes_and_what_it_guards_stays(fitted):
    text = HEAD + CAR + 'void f(Car *car, s32 n) {\n    play(n);\n    %s\n        car->id = 5;\n        stop(n);\n    %s\n    wait(n);\n}\n'
    fit, body = fitted(text % ('if (car->mode != 0) {', '}'), text % ('', ''))
    assert body.exact, (fit.log, body.source)


def test_what_a_passed_local_is_more_goes_where_the_c_sets_it(fitted):
    text = HEAD + FLOATS + 'void f(s32 n) {\n    f32 b;\n    play(n);\n    b = 0.5f - roll();%s\n    wait(n);\n    put(n, b);\n}\n'
    fit, body = fitted(text % '', (text % '').replace('0.5f - roll()', '(0.5f - roll()) * 3.0f'))
    assert body.exact and 'b = (0.5f - roll()) * 3.0f;' in body.source, (fit.log, body.source)


def test_the_same_stores_in_other_places_are_moved_together(fitted):
    text = HEAD + FLOATS + 'void f(f32 *m, f32 a) {\n    f32 s = roll();\n    f32 zero = 0.0f;\n    m[%d] = s;\n    m[%d] = a;\n    m[%d] = -s;\n    m[%d] = zero;\n    m[%d] = zero;\n}\n'
    fit, body = fitted(text % (5, 6, 9, 0, 1), text % (0, 1, 4, 5, 9))
    assert body.exact, (fit.log, body.source)


def test_an_address_with_no_relocation_recorded_is_a_global_like_any_other():
    code = [0x3c028010, 0x10400002, 0x84430010, 0x24040001, 0x3c050012, 0x8ca60004]  # lui; beqz; lh in its slot; li; a lui of no RAM; lw
    found = twin_evidence.unrecorded(code, {}, 0x80001000)
    assert found == {0: (twin_evidence.HI16, 0x80100010, 0), 2: (twin_evidence.LO16, 0x80100010, 0)}
    assert twin_evidence.unrecorded(code, {0: (5, 1, 0), 2: (6, 1, 0)}, 0x80001000) == {}


def test_a_number_the_compiler_keeps_in_memory_is_read_from_the_target_s(fitted, monkeypatch):
    import struct
    text = HEAD + CAR + 'void f(Car *car) {\n    car->x = car->y * %s;\n}\n'
    monkeypatch.setattr(Net, 'reader', lambda self, proj, fn: lambda address, size: struct.pack('>d', 0.7)[:size])
    monkeypatch.setitem(ADDRESSES, '.rodata', 0x80100040)
    fit, body = fitted(text % '0.3', text % '0.7')
    assert '0.7' in body.source and ('pooled', 0) in fit.log or body.exact, (fit.log, body.source)


def test_the_result_the_target_keeps_is_stored(fitted):
    text = HEAD + CAR + 's32 find(s32);\nvoid f(Car *car, s32 n) {\n    play(n);\n    %sfind(4);\n    stop(n);\n}\n'
    fit, body = fitted(text % '', text % 'car->id = ')
    assert body.exact, (fit.log, body.source)


def test_a_parameter_stored_before_anything_else_is_no_saved_register(fitted):
    text = HEAD + 'void f(s32 a, s32 b) {\n%s    play(a);\n    stop(b);\n    wait(a);\n}\n'
    fit, body = fitted(text % '', text % '    D_A = a;\n')
    assert body.exact, (fit.log, body.source)


def test_numbers_added_to_a_global_s_address_change_together(fitted, tmp_path):
    text = HEAD + 'void both(u8 *, u8 *);\nvoid f(s32 n) {\n    play(n);\n    both((u8 *) &D_A + %s, (u8 *) &D_A + %s);\n}\n'
    net = Net(tmp_path, text % ('0x438', '0x4B0'))
    fit = twin_adapt.Fit(net, net.proj, net.fn, '')
    fit.computed, fit.left, fit.ends = True, 9, float('inf')
    body = fit.build(text % ('0x420', '0x498'))
    fit.at = fit.lines(body)
    [(edits,)] = fit._writer(body).addends()
    assert '+ 0x438, (u8 *) &d_a + 0x4b0);' in twin_evidence.replace(body.source, edits()).lower()


def test_a_look_alike_of_another_game_is_fitted_and_named_with_its_game(monkeypatch):
    seen, run = lane(monkeypatch, near(0))
    monkeypatch.setattr(twin_drafts, 'look_alikes', lambda *a, **kw: [])
    donor = {'id': 9, 'name': 'far', 'unit': 'u', 'vram': 0, 'matched_source': 'void far(void) {}', 'rom_offset': 0, 'project': {'name': 'Another Game'}}
    other = {**KMC, 'flags': [*KMC['flags'], '-g']}
    monkeypatch.setattr(twin_elsewhere, 'closest', lambda net, proj, fn, count: [(donor, .95)])
    monkeypatch.setattr(twin_elsewhere, 'options', lambda *a: [(None, 1), (other, 1.5)])
    monkeypatch.setattr(twin_elsewhere, 'look_alike', lambda *a: (donor, .95, ['void f(void) {}'], ''))
    monkeypatch.setattr(twin_elsewhere, 'closest_settings', lambda *a: other)
    assert run() is True and seen.fits == [other]
    [(config, _)] = seen.quietly
    assert config['compiler'] == KMC and 'compiler_ranges' not in config


def test_the_function_s_own_saved_c_is_fitted_once(monkeypatch):
    seen, run = lane(monkeypatch, near())
    monkeypatch.setattr(twin_drafts, 'look_alikes', lambda *a, **kw: [])
    assert run() is False and not seen.fits  # (nothing is saved)
    seen.fn['best_source'] = 'void f(void) {}'
    assert run() is False and [r[0] for r in seen.recorded] == [50] and 'its saved C fitted' in seen.recorded[0][1]
    assert run() is False and len(seen.fits) == 1
    seen.fn['best_source'] = seen.recorded[0][1]
    assert run() is False and len(seen.fits) == 2  # (what came closer is a new start)


def test_two_globals_exchanged_only_where_the_function_uses_them_itself(fitted):
    text = HEAD + ('static __inline__ void pair(s32 a, s32 b) {\n    D_A = a;\n    if (a != 0) {\n        play(a);\n    }\n    D_B = b;\n    stop(b);\n}\n'
                   'void f(s32 n) {\n    if (%s < 7) {\n        %s = (%s + n) & 7;\n        pair(D_A, D_B);\n    }\n}\n')
    donor, truth = text % (('D_B',) * 3), text % (('D_A',) * 3)
    made = twin_drafts.exchanged(donor, {'D_A': 'D_B', 'D_B': 'D_A'}, 'f')
    assert made[1] == truth and 'D_A = a;' in made[0] and 'pair(D_B, D_A)' in made[0]
    assert twin_drafts.exchanged(donor, {'D_A': 'D_C'}, 'f') == []
