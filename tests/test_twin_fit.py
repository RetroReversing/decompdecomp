"""A look-alike's C fitted to the target by the compiler's own output (app/twin_adapt.py, twin_evidence.py) and its autopilot lane."""
import json
import re
from types import SimpleNamespace

import pytest

from decompnet import scoring, toolchains
from decompnet.app import twin_adapt, twin_drafts, twin_evidence, twin_fit_autopilot, twin_statements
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
    assert fit.spent <= 9 and fit.net.compiled == fit.spent  # (3, then twice that lined up the other way)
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
          'best_score': best, 'size': 16, 'rom_offset': 0}
    look = {'id': 2, 'name': 'g', 'unit': 'u', 'vram': 0x80002000, 'matched_source': 'void g(void) {}', 'rom_offset': 16}
    seen = SimpleNamespace(fits=[], recorded=[], quietly=[], fn=fn)
    store = Store(fn)

    class Fit:
        spent = 1

        def __init__(self, net, proj, fn, header, settings=None, stop=None):
            self.settings = settings
            seen.fits.append(settings)

        def run(self, starts, fallback=''):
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
    monkeypatch.setattr(twin_drafts, 'look_alikes', lambda *a, **kw: [(look, .8, ['void f(void) {}'], '')])
    monkeypatch.setattr(toolchains, 'installed', lambda t: True)
    monkeypatch.setattr(scoring, 'diff', lambda a, b: SimpleNamespace(score=judged, bytes_match=judged == 0))
    monkeypatch.setattr('decompnet.app.trial_bookkeeping.count', lambda s, sql, args, key, **kw: s.settings.update([args]))
    proj = {'id': 1, 'slug': 'p', 'config': json.dumps({'compiler': own})}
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
