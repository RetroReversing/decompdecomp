import sqlite3
from types import SimpleNamespace

from decompnet import seeds
from decompnet.app import callee_prototypes
from decompnet.seeds import CALLEE_MARK

HEADER = 'typedef unsigned char u8;\ntypedef float f32;\ntypedef int s32;\n'


def test_a_matched_definition_gives_its_prototype():
    source = 'typedef struct { u8 b; } Def;\ns32 spawn(u8 kind, Def *def, void (*unused)) {\n    return kind;\n}\n'
    assert callee_prototypes.prototype(source, 'spawn', HEADER) is None  # a function pointer is left out
    source = ('typedef struct { u8 b; } Def;\n'
              's32 spawn(u8 kind, Def *def, const char *label, f32 x, f32 m[4]) {\n    return def->b;\n}\n')
    line, types = callee_prototypes.prototype(source, 'spawn', HEADER)
    assert line == 's32 spawn(u8, void *, char *, f32, f32 *);'
    assert types == {'s32', 'u8', 'f32'}


def test_a_type_only_the_callee_declares_is_not_passed_by_value():
    assert callee_prototypes.prototype('void f(Vec v) {\n}\n', 'f', HEADER) is None
    assert callee_prototypes.prototype('static void f(s32 v) {\n}\n', 'f', HEADER) is None
    assert callee_prototypes.prototype('void f() {\n}\n', 'f', HEADER) is None
    assert callee_prototypes.prototype('void f(void) {\n    D = 1;\n}\n', 'f', HEADER) == ('void f(void);', set())


def test_an_empty_function_does_not_say_it_takes_nothing():
    # a debug print compiled out: its callers still load arguments, which a (void) prototype would drop from drafts
    for body in ('{\n}', '{\n    /* compiled out */\n}', '{\n    return;\n}'):
        assert callee_prototypes.prototype(f'void f(void) {body}\n', 'f', HEADER) is None
    # parameters its source does name are still evidence
    assert callee_prototypes.prototype('void f(s32 a) {\n}\n', 'f', HEADER) == ('void f(s32);', {'s32'})


def test_only_matched_callees_the_header_does_not_declare():
    class Store:
        def all(self, query, project, *names):
            assert names == ('spawn',)
            return [{'name': 'spawn', 'matched_source': 'void spawn(f32 x) {\n}\n'}]

    class Net:
        def project_store(self, project):
            return Store()

    asm = 'jal        spawn\nnop\njal        known\njal        outer\n'
    lines, types = callee_prototypes.of_callees(Net(), {'id': 1, 'arch': 'mips'}, {'name': 'outer'}, asm,
                                                HEADER + 'void known(s32);\n')
    assert lines == ['void spawn(f32); ' + seeds.CALLEE_MARK]
    assert types == {'f32'}


def test_the_draft_declares_the_prototypes_it_was_given(monkeypatch):
    monkeypatch.setattr(seeds, '_generate_from_asm', lambda *args, **kwargs: 'void outer(void) {\n    spawn(1.0f);\n}\n')
    context = 'typedef float f32;\nvoid spawn(f32); ' + seeds.CALLEE_MARK
    draft = seeds.generate_from_asm('', 'outer', 'gcc-2.7.2-kmc', context, valid=True)
    assert draft.startswith('void spawn(f32); ' + seeds.CALLEE_MARK + '\n')


def test_a_pass_through_stub_takes_the_libm_prototype_it_forwards_to():
    class Store:
        def all(self, query, project, *names):
            return [{'name': 'f32Sqrt', 'matched_source': 'void f32Sqrt(void) {\n    sqrtf();\n}\n'},
                    {'name': 'go', 'matched_source': 'void go(void) {\n    helper();\n}\n'}]

    class Net:
        def project_store(self, project):
            return Store()

    lines, _ = callee_prototypes.of_callees(Net(), {'id': 1, 'arch': 'mips'}, {'name': 'outer'}, 'jal f32Sqrt\njal go\n', HEADER)
    assert lines == ['float f32Sqrt(float); ' + seeds.CALLEE_MARK]  # an unknown forwarded function: m2c's own guess


def test_the_function_takes_its_parameters_from_its_matched_callers():
    caller = 'void tick(void *enemy, f32 param) {\n    update(enemy, param);\n}\n'
    row = {'name': 'tick', 'status': 'matched', 'matched_source': caller}

    class Store:
        def one(self, query, project, name):
            return row

    class Net:
        def project_store(self, project):
            return Store()

        def xrefs(self, proj, fn):
            return {'called_by': {0x80: {0x40}}, 'names': {0x40: 'tick'}}

    asm = 'mtc1 $at, $f12\nsw $a2, 0x40($sp)\njal helper\nlwc1 $f4, 0x40($sp)\n'
    fn = {'name': 'update', 'vram': 0x80}
    line = callee_prototypes.own_prototype(Net(), {'id': 1}, fn, asm, HEADER)
    assert line == 'void update(void *, float, float);'
    assert callee_prototypes.own_prototype(Net(), {'id': 1}, fn, 'sw $a2, 0x40($sp)\n', HEADER) == ''
    assert callee_prototypes.own_prototype(Net(), {'id': 1}, fn, asm, HEADER + 'void update(void);\n') == ''


def test_a_variadic_callee_keeps_its_ellipsis():
    # o32 passes a variadic function's floats in $a0-$a3: a prototype without the `...` can't give the caller's code
    assert callee_prototypes.prototype('s32 printTo(u8 *out, char *format, ...) {\n    return 0;\n}\n', 'printTo', HEADER) == (
        's32 printTo(u8 *, char *, ...);', {'s32', 'u8'})
    assert callee_prototypes.prototype('void log(...) {\n    D = 1;\n}\n', 'log', HEADER) is None


def test_an_unmatched_callee_given_leftover_floats_is_declared_from_the_registers_it_reads():
    """m2c passed $f12/$f14, left from the arithmetic, in front of the two pointers the callee's code reads."""
    listing = ('glabel callee\n/* 0 0 0 */ lw $v1, 0x0($a0)\n/* 0 0 0 */ lwc1 $f2, 0x0($a1)\n'
               '/* 0 0 0 */ jr $ra\n/* 0 0 0 */ nop\n')
    draft = ('M2C_UNK callee(f32, f32, s32, void *);         /* extern */\n\nvoid f(void *arg0) {\n'
             '    callee(temp, 1.5f, 1, arg0);\n}\n')

    class Store:
        def all(self, sql, *args):
            return [] if "status='matched'" in sql else [{'name': 'callee', 'vram': 0x80000000, 'asm': listing}]

    net = SimpleNamespace(project_store=lambda _id: Store())
    proj, fn = {'id': 1, 'arch': 'mips'}, {'name': 'f'}
    assert callee_prototypes.from_registers(net, proj, fn, draft, '') == [
        f'void callee(void *, void *); {CALLEE_MARK}']
    assert callee_prototypes.from_registers(net, proj, fn, draft, 'void callee(f32, f32);') == []
    integers = draft.replace('callee(f32, f32, s32, void *)', 'callee(s32, void *)')
    assert callee_prototypes.from_registers(net, proj, fn, integers, '') == []


def test_an_unmatched_callee_that_reads_only_float_registers_is_declared_with_floats():
    """m2c passed $a0's leftovers beside the floats the callee's code reads."""
    reads_floats = ('glabel callee\n/* 0 0 0 */ c.lt.s $f12, $f14\n/* 0 0 0 */ mov.s $f0, $f12\n'
                    '/* 0 0 0 */ jr $ra\n/* 0 0 0 */ nop\n')
    draft = ('M2C_UNK callee(f32, f32, s32 *);                /* extern */\n\nvoid f(void) {\n'
             '    D = callee(temp, 1.5f, &sp10);\n}\n')

    def declared(listing):
        class Store:
            def all(self, sql, *args):
                return [] if "status='matched'" in sql else [{'name': 'callee', 'vram': 0x80000000, 'asm': listing}]
        net = SimpleNamespace(project_store=lambda _id: Store())
        return callee_prototypes.from_registers(net, {'id': 1, 'arch': 'mips'}, {'name': 'f'}, draft, '')

    assert declared(reads_floats) == [f'f32 callee(f32, f32); {CALLEE_MARK}']
    # a later block may read what the entry path does not reach, and a double is not two floats
    assert declared(reads_floats + '/* 0 0 0 */ lw $v0, 0x0($a2)\n') == []
    assert declared(reads_floats.replace('c.lt.s', 'c.lt.d')) == []


def test_a_void_callee_whose_result_the_caller_reads_is_left_to_m2c():
    """The value of the first call is kept by the next call's delay slot: declared void, m2c gave it to the second."""
    read = callee_prototypes.result_read
    kept = 'jal        spawn\nori        $a2, $a2, 1\naddu       $a0, $s1, $zero\njal        other\n addu      $s2, $v0, $zero\n'
    assert read(kept, 'spawn') and not read(kept, 'other')
    assert read('/* 1 2 3 */  jal spawn\nnop\nsw         $v0, 0x10($sp)\n', 'spawn')
    assert read('jal spawn\nnop\nbeqz       $v0, .L1\nnop\n', 'spawn')
    assert not read('jal spawn\naddu $s0, $v0, $zero\nlui $v0, 1\nsw $v0, 0($s0)\n', 'spawn')  # (the slot runs before the call)
    assert not read('jal spawn\nnop\n.L800:\naddu $s0, $v0, $zero\n', 'spawn')
    assert not read('jal spawn\nnop\njal other\nnop\naddu $s0, $v0, $zero\n', 'spawn')


def test_float_result_evidence_respects_overwrites_and_control_flow():
    read = callee_prototypes.result_read
    for result in ('f0', 'fv0', 'fv0f'):
        assert read(f'jal length\nnop\ncvt.d.s $f2, ${result}\n', 'length')
        assert read(f'jal length\nnop\nswc1 ${result}, 0($s0)\n', 'length')
        assert not read(f'jal length\nnop\nmtc1 $zero, ${result}\nswc1 ${result}, 0($s0)\n', 'length')
    assert read('jal length\nnop\ncvt.s.d $f4, $f0\n', 'length')
    assert read('jal length\nnop\nmfc1 $s0, $f0\n', 'length')
    assert read('jal length\nnop\njal consume\nmov.s $f12, $f0\n', 'length')
    assert not read('jal length\nmov.s $f12, $f0\njr $ra\nnop\n', 'length')
    assert not read('jal length\nnop\nlwc1 $f0, 0($s0)\nmov.s $f12, $f0\n', 'length')
    assert not read('jal length\nnop\njal other\nnop\nmov.s $f12, $f0\n', 'length')
    assert not read('jal length\nnop\nb label\nnop\nmov.s $f12, $f0\n', 'length')
    assert not read('jal length\nnop\nlabel:\nmov.s $f12, $f0\n', 'length')
    assert read('jal length\nnop\naddu $s0, $2, $zero\n', 'length')


def test_a_void_callee_is_checked_for_a_project_row_as_the_store_gives_it():
    """The app passes a sqlite3.Row, which has no .get: asking it for one ended every draft of a function that calls a
    matched void function, and the brief fell back to the stored draft without saying so."""
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    project = db.execute("SELECT 1 AS id, 'mips' AS arch").fetchone()

    class Store:
        def all(self, *args):
            return [{'name': 'stop', 'matched_source': 'void stop(int a) { helper(a); }'}]

    class Net:
        def project_store(self, project):
            return Store()

    lines, _ = callee_prototypes.of_callees(Net(), project, {'name': 'outer'}, 'jal stop\nnop\n', '')
    assert lines == [f'void stop(int); {CALLEE_MARK}']


def test_float_consumption_prevents_matched_void_prototype_injection():
    class Store:
        def all(self, *args):
            return [{'name': 'length', 'matched_source': 'void length(float *v) { helper(v); }'}]

    class Net:
        def project_store(self, project):
            return Store()

    def prototypes(assembly, processor='mips'):
        return callee_prototypes.of_callees(Net(), {'id': 1, 'arch': processor}, {'name': 'outer'}, assembly, '')[0]

    assert prototypes('jal length\nnop\ncvt.d.s $f2, $f0\n') == []
    assert prototypes('jal length\nnop\nmtc1 $zero, $f0\ncvt.d.s $f2, $f0\n') == [
        f'void length(float *); {CALLEE_MARK}']
    # Other processors have no call-site reader yet; do not interpret their assembly as MIPS.
    for processor in ('arm', 'ppc', 'x86'):
        assert not callee_prototypes.result_read('jal length\nnop\ncvt.d.s $f2, $f0\n', 'length', processor)
