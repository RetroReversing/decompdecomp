"""Drafts made with the record types, prototypes and callers' arguments of matched functions (app/matched_types.py)."""
import pytest

from decompnet import seeds
from decompnet.app import matched_types as mt
from decompnet.seeds import HeaderIndex

HEADER = 'typedef unsigned char u8;\ntypedef signed char s8;\ntypedef short s16;\ntypedef int s32;\ntypedef float f32;\n'
SPARK = 'typedef struct { f32 x; f32 y; s32 life; } Spark;\n'
DRAWS = SPARK + ('extern Spark gSparks[8];\ns32 burnSpark(Spark *spark, f32 by) {\n    return spark->life;\n}\n')
CALLER = SPARK + ('extern Spark gSparks[8];\ns32 ageSpark(Spark *spark, f32 by);\n'
                  'void ageAll(void) {\n    f32 dt;\n    ageSpark(&gSparks[2], dt);\n}\n')
ASM = """glabel ageSpark
lui        $v0, %hi(D_80200008)
lw         $v1, %lo(D_80200008)($v0)
jal        burnSpark
nop
"""
PLAIN = 's32 ageSpark(s32 arg0, s32 arg1) {\n    return burnSpark(arg0, arg1);\n}\n'
SYMBOLS = {'gSparks': 0x80200000, 'D_80200008': 0x80200008}
ROWS = [{'name': 'ageAll', 'vram': 0x100, 'status': 'matched', 'matched_source': CALLER},
        {'name': 'burnSpark', 'vram': 0x200, 'status': 'matched', 'matched_source': DRAWS}]


class Net:
    def __init__(self, rows=ROWS):
        self.rows = rows

    def project_store(self, project):
        return self

    def symbols(self, project):
        return self

    def cfg(self, proj):
        return {}

    def resolve(self, name):
        return SYMBOLS.get(name)

    def all(self, query, project, *wanted):
        key = 'vram' if 'vram IN' in query else 'name'
        return [r for r in self.rows if r[key] in wanted]

    def xrefs(self, proj, fn):
        users = {r['vram'] for r in self.rows}
        return {'used_by': {0x80200008: users, 0x80200000: users}, 'called_by': {0x300: {0x100}} if self.rows else {}, 'names': {0x100: 'ageAll'}}

    def _asm_text(self, fn, proj):
        return ASM


PROJ, FN = {'id': 1, 'arch': 'mips'}, {'name': 'ageSpark', 'vram': 0x300, 'seed': PLAIN, 'asm': ASM}


@pytest.fixture(autouse=True)
def rows(monkeypatch):
    monkeypatch.setattr(mt.xref_evidence, 'row', lambda net, proj, refs, address: next(r for r in net.rows if r['vram'] == address))


def layouts(text):
    return mt.Layouts([d.text for d in HeaderIndex(HEADER + text).decls])


def test_a_records_size_follows_o32_alignment():
    known = layouts('typedef struct { u8 kind; f32 at[3]; u8 on; } Lamp;\ntypedef struct { Lamp lamps[2]; Lamp *next; } Row;\n'
                    'typedef struct { u8 a : 3; } Bits;\n')
    assert known.of('Lamp') == (20, 4) and known.of('Row') == (44, 4) and known.of('Lamp', 1) == (4, 4)
    assert known.of('Lamp', 0, '[2][0x10 - 0xC]') == (160, 4)
    assert known.of('Bits') is None and known.of('Lamp', 0, '[COUNT]') is None  # not known, so nothing is scaled by it
    assert known.first('Row') == 'u8'  # through the nested records


def test_a_symbol_inside_a_matched_neighbours_record_is_that_records_member():
    asm, context, declarations, types, _ = mt.prepare(Net(), PROJ, FN, ASM, HEADER, HEADER, PLAIN)
    assert 'extern Spark gSparks[8];' in declarations and declarations.count('} Spark;') == 1
    assert 'la        $v0, gSparks' in asm and '0x8($v0)' in asm and 'D_80200008' not in asm
    assert types == {'gSparks': ('Spark', 0, '[8]')}
    # a callee's prototype with its own types, and this function's own as its caller passes them
    assert 's32 burnSpark(Spark *spark, f32 by);' in context
    assert context.rstrip().endswith('s32 ageSpark(Spark *, f32);')


def test_nothing_known_means_no_second_draft_and_an_unchanged_receipt():
    assert mt.prepare(Net([]), PROJ, FN, ASM, HEADER, HEADER, PLAIN) is None
    assert mt.marked('plan', Net([]), PROJ, FN, HEADER, HEADER) == 'plan'
    assert mt.candidates(Net([]), PROJ, FN, ASM, HEADER, HEADER, lambda *_: pytest.fail('m2c ran'), PLAIN) == []
    assert mt.prepare(Net(), {**PROJ, 'arch': 'ppc'}, FN, ASM, HEADER, HEADER, PLAIN) is None
    before = mt.marked('plan', Net(), PROJ, FN, HEADER, HEADER)
    changed = [ROWS[0], {**ROWS[1], 'matched_source': DRAWS.replace('f32 by', 's32 by')}]
    assert before != 'plan' and mt.marked('plan', Net(changed), PROJ, FN, HEADER, HEADER) != before  # a neighbour changed: drafted again


def test_one_m2c_run_and_at_most_two_compiles():
    runs = []

    def generate(asm, context):
        runs.append(context)
        return 's32 ageSpark(Spark *arg0, f32 arg1) {\n    return burnSpark(arg0, arg1);\n}\n'
    made = mt.candidates(Net(), PROJ, FN, ASM, HEADER, HEADER, generate, PLAIN)
    assert len(runs) == 1 and 1 <= len(made) <= mt.LIMIT and made[0][0] == 'matched_types'
    assert made[0][1].index('} Spark;') < made[0][1].index('ageSpark(Spark *arg0')

    def refuses(asm, context):
        raise seeds.DraftError('syntax error')
    assert mt.candidates(Net(), PROJ, FN, ASM, HEADER, HEADER, refuses, PLAIN) == []


def test_callers_that_disagree_give_no_parameters():
    other = {**ROWS[0], 'matched_source': CALLER.replace('dt);\n}', 'dt);\n    ageSpark(&gSparks[1]);\n}')}
    context = mt.prepare(Net([other, ROWS[1]]), PROJ, FN, ASM, HEADER, HEADER, PLAIN)[1]
    assert 's32 ageSpark(' not in context


def test_two_records_of_one_name_are_both_kept():
    header = HeaderIndex(HEADER)
    prelude = mt.Prelude(header)
    first = mt.Source('a', HEADER + 'typedef struct { s32 a; } Item;\nextern Item gA;\n', header)
    second = mt.Source('b', HEADER + 'typedef struct { f32 b; } Item;\nextern Item gB;\n', header)
    assert prelude.add(first, 'extern Item gA;') == 'extern Item gA;'
    assert prelude.add(first, 'extern Item gC;') == 'extern Item gC;'
    assert prelude.add(second, 'extern Item gB;') == 'extern Item_2 gB;'
    assert len(prelude.lines) == 2
    # `typedef struct Obj Obj;` before the record is one type, not a clash
    forward = mt.Source('c', HEADER + 'typedef struct Obj Obj;\nstruct Obj { Obj *next; };\nextern Obj *gObj;\n', header)
    assert mt.Prelude(header).add(forward, 'extern Obj *gObj;') == 'extern Obj *gObj;'


def test_m2cs_byte_sums_on_typed_pointers_become_elements_or_bytes():
    known = layouts(SPARK)
    draft = ('extern Spark gSparks[8];\nvoid f(Spark *arg0, s32 arg1) {\n    Spark *var_v0;\n\n'
             '    var_v0 = arg0 + 0x18;\n    var_v0 += 0xC;\n    var_v0 = arg0 + (arg1 * 0xC);\n    arg1 = *(arg0 + 4);\n    var_v0 = gSparks + arg1;\n}\n')
    out = mt.scaled(draft, 'f', {}, known)
    assert 'var_v0 = arg0 + (2);' in out and 'var_v0 += 1;' in out and 'var_v0 = arg0 + (arg1);' in out
    assert '*(f32 *)((s8 *)arg0 + 4)' in out  # inside an element: bytes, read as the record's first member
    assert '(s8 *)gSparks + arg1' in out
    # a row of a two-dimensional array is no read of its first member
    row = 'extern Spark gRows[2][4];\nvoid f(s32 arg0) {\n    D = (*gRows)[arg0].life + *gRows;\n}\n'
    assert '(*gRows)[arg0].life + *(f32 *)gRows;' in mt.scaled(row, 'f', {}, known)
    # an untyped address steps bytes too: `&D_x + i * 4` of an s32 would be 16 bytes an entry
    out = mt.scaled('extern s32 D_80100000;\ns32 g(s32 arg0) {\n    return *(&D_80100000 + (arg0 * 4));\n}\n', 'g', {}, known)
    assert 'return *(s32 *)((s8 *)&D_80100000 + (arg0 * 4));' in out
    # a product is no pointer read, and bytes stay bytes
    same = 's32 h(s8 *arg0, s32 arg1) {\n    s32 temp;\n\n    temp = arg1 * arg1;\n    return *(arg0 + 4) + (temp * temp);\n}\n'
    assert mt.scaled(same, 'h', {}, known) == same


def test_a_record_m2c_prints_again_replaces_ours_once():
    ours = 'typedef struct { s32 a; } Item;\nextern Item gA;'
    draft = 'typedef struct {\n    s32 a;\n    s32 unk4;\n} Item;\n\nvoid f(void) {\n}\n'
    declarations, rest = mt._completed(ours, draft, 'f')
    assert 'unk4' in declarations and declarations.index('} Item;') < declarations.index('gA') and 'typedef' not in rest


@pytest.mark.skipif(not seeds.available(), reason='m2c is not installed')
def test_the_draft_names_the_members():
    asm = ('glabel ageSpark\nlui        $v0, %hi(D_80200008)\nlw         $v1, %lo(D_80200008)($v0)\nlw         $a0, 0x8($a0)\n'
           'jr         $ra\naddu       $v0, $v1, $a0\n')
    made = mt.candidates(Net(), PROJ, FN, asm, HEADER, HEADER,
                         lambda text, context: seeds.run_m2c(text, 'ageSpark', 'mips-gcc-c', context, valid=True), PLAIN)
    assert 'gSparks[0].life' in made[0][1] or 'gSparks->life' in made[0][1]
    assert 'arg0->life' in made[0][1]
