"""Rewrites that read where the project's symbols lie (app/symbol_neighbours.py), on homemade functions."""
from types import SimpleNamespace

from decompnet.app import deep_permuter, prove_chain, symbol_neighbours
from decompnet.rom.symbols import Symbol, SymbolTable

CURSOR = '''extern u8 *gCursor;
void fail(void);

void take(s32 size) {
    gCursor += size;
    if (gCursor >= (u8 *) &gCursor) {
        fail();
    }
}
'''


def only(children, family):
    return [child for found, child in children if found == family]


def test_a_cursor_compared_with_its_own_address_ends_the_buffer_before_it():
    addresses = {'gCursor': 0x80001100, 'sPool': 0x80001000}
    [child] = only(symbol_neighbours.variants(CURSOR, 'take', '', addresses), symbol_neighbours.BOUND)
    assert 'if (gCursor >= &sPool[256]) {' in child and 'extern u8 sPool[256];\nvoid take' in child
    # declared already: as bytes, as something else, in the header; in a way that can't be read: left alone
    [child] = symbol_neighbours.variants('extern u8 sPool[];\n' + CURSOR, 'take', '', addresses)
    assert '&sPool[256]' in child[1] and child[1].count('extern u8 sPool') == 1
    [child] = symbol_neighbours.variants(CURSOR, 'take', '', addresses, header='extern s32 sPool[64];\n')
    assert 'gCursor >= ((u8 *) sPool + 256)' in child[1] and 'extern u8 sPool' not in child[1]
    assert symbol_neighbours.variants(CURSOR, 'take', '', addresses, header='extern s32 a, sPool[64];\n') == []
    # another processor's listing doesn't matter to it, a far or missing neighbour does
    assert symbol_neighbours.variants(CURSOR, 'take', '', addresses, arch='arm')
    assert symbol_neighbours.variants(CURSOR, 'take', '', {**addresses, 'sPool': 0x80001100 - 0x20000}) == []
    assert symbol_neighbours.variants(CURSOR, 'take', '', {'gCursor': 0x80001100}) == []


TASK = '''extern u8 bootStart[];
extern u8 textStart[];

void build(Task *t, s32 other) {
    t->size = (u32) textStart - (u32) bootStart;
    if (!other) {
        t->code = textStart;
    }
}
'''
WRITE = 'lui        $a1, %hi({0})\naddiu      $a1, $a1, %lo({0})\n'


def test_an_address_written_out_twice_is_given_its_second_name_at_one_use():
    twice = WRITE.format('textStart') * 2 + WRITE.format('bootStart')
    addresses = {'textStart': 0x80003010, 'bootStart': 0x80002F40, 'bootEnd': 0x80003010}
    children = only(symbol_neighbours.variants(TASK, 'build', twice, addresses), symbol_neighbours.SECOND_NAME)
    assert len(children) == 2 and all('extern u8 bootEnd[];\nvoid build' in child for child in children)
    assert '(u32) bootEnd - (u32) bootStart' in children[0] and 't->code = textStart;' in children[0]
    assert '(u32) textStart - ' in children[1] and 't->code = bootEnd;' in children[1]
    # with the judge's rows, only where the C writes it out less often than the target
    lost = [('<', 'addiu $a1, $a1, %lo(textStart)', '')]
    assert len(symbol_neighbours.variants(TASK, 'build', twice, addresses, rows=lost)) == 2
    moved = [('r', 'addiu $a1, $a1, %lo(textStart)', 'addiu $a2, $a2, %lo(textStart)')]
    assert symbol_neighbours.variants(TASK, 'build', twice, addresses, rows=moved) == []
    # no second symbol there: the address's own name, which the app never turns back into the first one
    del addresses['bootEnd']
    [first, _] = only(symbol_neighbours.variants(TASK, 'build', twice, addresses), symbol_neighbours.SECOND_NAME)
    assert '(u32) data_80003010 - ' in first
    assert SymbolTable([]).resolve('data_80003010') == 0x80003010
    # written once, read on another processor, or its value used instead of its address: nothing
    assert symbol_neighbours.variants(TASK, 'build', WRITE.format('textStart'), addresses) == []
    assert symbol_neighbours.variants(TASK, 'build', twice, addresses, arch='x86') == []
    value = TASK.replace('extern u8 textStart[];', 'extern u32 textStart;')
    assert symbol_neighbours.variants(value, 'build', twice, addresses) == []


LOST = '''typedef struct { s32 pad[4]; s32 round; } Match;
extern char gMatch[];
s32 isOver();
void draw(void *);

void show(void) {
    s32 n = ((Match *) gMatch)->round;
    if (n == 9) {
        n = isOver() != 0;
    }
    while (n--) {
        draw(gMatch);
    }
}
'''
LOST_ASM = '''lui $v0, %hi(gMatch)
addiu $a0, $v0, %lo(gMatch)
lw $t0, 0x10($a0)
bne $t0, $v0, .L1
sw $t0, 0x18($sp)
jal isOver
nop
.L1:
lui $a0, %hi(gMatch)
jal draw
addiu $a0, $a0, %lo(gMatch)
'''


def test_the_argument_a_call_lost_takes_the_second_name_with_the_read_before_it():
    addresses = {'gMatch': 0x80003010}
    # one name keeps the address in a register, so the target writes it out no more often than the C does
    same = [('r', 'addiu $a0, $v0, %lo(gMatch)', 'addiu $s1, $v0, %lo(gMatch)')]
    [child] = only(symbol_neighbours.variants(LOST, 'show', LOST_ASM, addresses, rows=same), symbol_neighbours.SECOND_NAME)
    assert 'extern char data_80003010[];\nvoid show' in child
    assert '((Match *) data_80003010)->round' in child and 'isOver(data_80003010) != 0' in child
    assert 'draw(gMatch);' in child
    # $a0 written again on the way, or a callee declared to take nothing: no argument was lost
    again = LOST_ASM.replace('jal isOver\n', 'addu $a0, $zero, $zero\njal isOver\n')
    assert symbol_neighbours.variants(LOST, 'show', again, addresses, rows=same) == []
    void = LOST.replace('s32 isOver();', 's32 isOver(void);')
    assert symbol_neighbours.variants(void, 'show', LOST_ASM, addresses, rows=same) == []


TRACK = '''typedef struct { s16 v[3]; } Point;
extern u16 gCount;
extern Point *gPoints;
extern u8 gFar;

s32 last(s32 at) {
    if (at >= ((struct { u16 v; } *) &gCount)->v - 1) {
        at = gFar;
    }
    return gPoints[at].v[0];
}
'''


def test_a_scalar_held_by_its_address_and_the_global_after_it_are_one_record():
    addresses = {'gCount': 0x80001000, 'gPoints': 0x80001004, 'gFar': 0x80001020}
    asm = WRITE.format('gCount') + 'lhu        $v0, 0x0($a1)\nlui $v0, %hi(gPoints)\nlw $v0, %lo(gPoints)($v0)\n'
    [child] = only(symbol_neighbours.variants(TRACK, 'last', asm, addresses), symbol_neighbours.RECORD)
    assert 'typedef struct { u16 unk0; Point *unk4; } gCount_record;\nextern gCount_record gCount;\n' in child
    assert 'extern Point *gPoints' not in child and 'extern u8 gFar;' in child
    assert 'at >= gCount.unk0 - 1' in child and 'return gCount.unk4[at].v[0];' in child
    # reached through the same register, however far: padded to where it lies
    far = asm.replace('lhu        $v0, 0x0($a1)', 'lhu        $v0, 0x0($a1)\nlbu $v1, 0x20($a1)')
    [child] = only(symbol_neighbours.variants(TRACK, 'last', far, addresses), symbol_neighbours.RECORD)
    assert 'Point *unk4; u8 pad8[24]; u8 unk20; }' in child and 'at = gCount.unk20;' in child
    # read where it lies: a scalar of its own
    alone = 'lui $v0, %hi(gCount)\nlhu $v0, %lo(gCount)($v0)\n'
    assert symbol_neighbours.variants(TRACK, 'last', alone, addresses) == []


def network():
    table = SymbolTable([Symbol('gCursor', 0x80001100, 4), Symbol('sPool', 0x80001000), Symbol('take', 0x80000000, 64, 'func'),
                         Symbol('poolEnd', 0x80001100), Symbol('unrelated', 0x80009000)])
    table.alias(Symbol('gCursor', 0x80001100, 4))
    return SimpleNamespace(is_rom=lambda proj: True, symbols=lambda pid: table,
                           _context=lambda pid, unit: {'header': ''})


FN = {'id': 1, 'name': 'take', 'vram': 0x80000000, 'unit': '', 'asm': 'lw $v0, %lo(D_80001100)($v0)\n', 'best_source': CURSOR,
      'best_score': 40, 'status': 'open'}
PROJ = {'id': 1, 'slug': 'game', 'arch': 'mips'}


def test_the_addresses_are_the_named_symbols_their_other_names_and_the_one_before():
    found = symbol_neighbours.read(network(), PROJ, FN, CURSOR)
    assert found == {'gCursor': 0x80001100, 'D_80001100': 0x80001100, 'poolEnd': 0x80001100, 'sPool': 0x80001000}
    fork = network()
    fork.is_rom = lambda proj: False
    assert symbol_neighbours.read(fork, PROJ, FN, CURSOR) == {}
    assert symbol_neighbours.proposals(SimpleNamespace(), PROJ, FN, CURSOR, '') == []


def test_prove_chain_offers_them_beside_the_librarys_families(monkeypatch):
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    generate = prove_chain.generator(network(), PROJ, FN, ['-O2'])
    assert [family for family, _ in generate(CURSOR)] == [symbol_neighbours.BOUND]


def test_the_deep_permuter_tries_them_first_and_goes_on_from_a_better_one(monkeypatch):
    monkeypatch.setattr(deep_permuter.repair_ranking, 'evidence', lambda *a: [])
    judged, net = [], network()
    rows = [dict(FN)]
    net._function = lambda name, slug: rows[-1]

    def score(agent, proj, fn, candidate, best, fork):
        judged.append(candidate)
        rows.append({**FN, 'best_source': candidate, 'best_score': 7})
        return 7
    search = SimpleNamespace(net=net, log=lambda line: None, check=lambda: None, _score=score,
                             _trial_proposals=lambda agent, proj, fn, candidates, fork: candidates)
    search._first_better = lambda *a: deep_permuter.Search._first_better(search, *a)
    assert deep_permuter.Search.symbol_neighbours_pass(search, None, PROJ, FN, 40, None) == 7
    assert len(judged) == 1 and '&sPool[256]' in judged[0]
    assert deep_permuter.Search.symbol_neighbours_pass(search, None, PROJ, FN, 40, 'fork') == 40


def test_a_long_comment_after_a_declaration_is_read_at_once():
    import time
    source = 'extern u8 sOther' + ' ' * 4000 + '[4], x;\n' * 3 + CURSOR
    start = time.process_time()
    symbol_neighbours.variants(source, 'take', WRITE.format('gCursor'), {'gCursor': 0x80001100, 'sPool': 0x80001000})
    assert time.process_time() - start < 2


MENU = '''extern u8 gMenu;
extern u8 D_80001001;

void fill(s32 i) {
    *(&gMenu + i * 2) = 1;
    *(&D_80001001 + i * 2) = 2;
}
'''


def record_family(asked):
    """A stand-in for a library module that joins `D_<address>` globals: like them, it reads addresses off the names."""
    def variants(source, name, header='', asm=''):
        asked.append((source, header, asm))
        if 'extern u8 D_80001000;' not in source:
            return [('typed_record_loops', source.replace('= 2;', '= 3;'))]
        return [('typed_record_loops', source.replace('*(&D_80001000 + i * 2)', 'D_80001000[i].unk0')),
                ('typed_record_loops', source.replace('= 2;', '= 3;'))]
    needs = ('source', 'name', 'header', 'asm')
    return SimpleNamespace(module='typed_record_loops', families=('typed_record_loops',), needs=needs,
                           arguments=lambda context: {key: context[key] for key in needs}), variants


def test_record_families_read_named_globals_by_address(monkeypatch):
    from decompnet.app import library_registry
    asked = []
    repair, variants = record_family(asked)
    other = SimpleNamespace(module='unrelated', families=('unrelated',), needs=(), arguments=lambda context: {})
    monkeypatch.setattr(library_registry, 'runnable', lambda *a, **k: [other, repair])
    monkeypatch.setattr(library_registry, 'library_rules', lambda: [repair])
    monkeypatch.setattr(library_registry, 'run_rule', lambda module, **context: variants(**context))
    asm = 'lui $at, %hi(func_80001000)\nsb $v0, %lo(gMenu)($at)\n'
    addresses = {'gMenu': 0x80001000, 'D_80001001': 0x80001001}
    children = symbol_neighbours.variants(MENU, 'fill', asm, addresses, header='extern s32 gMenuOther;\n')
    # the child has the global's own name again, and what the family offers without the addresses isn't repeated
    assert only(children, 'typed_record_loops') == [MENU.replace('*(&gMenu + i * 2)', 'gMenu[i].unk0')]
    assert 'extern u8 D_80001000;' in asked[0][0] and '%hi(D_80001000)' in asked[0][2] and '%lo(D_80001000)' in asked[0][2]
    # nothing named, the address spelled already by another symbol of the C, or no address: nothing to ask
    asked.clear()
    assert only(symbol_neighbours.variants(MENU.replace('gMenu', 'D_80001000'), 'fill', asm, addresses), 'typed_record_loops') == []
    symbol_neighbours.variants('extern u8 D_80001000;\n' + MENU, 'fill', asm, addresses)
    symbol_neighbours.variants(MENU, 'fill', asm, {'D_80001001': 0x80001001})
    assert asked == []
