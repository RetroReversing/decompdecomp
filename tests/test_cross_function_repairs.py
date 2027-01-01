from types import SimpleNamespace

from decompnet import structs
from decompnet.app import cross_function_repairs as repairs
from decompnet.app import deep_handoff, experiment_evidence
from tests.test_deep_permuter import setup
from tests.test_deep_switch_loop import rows


def test_call_contract_uses_delay_slot_and_callee_entry(monkeypatch):
    source = 'int callee(int x);\nint f(int x) { return callee(x); }\n'
    asm = 'move $a0, $s0\njal callee\naddiu $a1, $zero, 7\n'
    callee_asm = ('/* 0 80000000 00851021 */ addu $v0, $a0, $a1\n'
                  '/* 4 80000004 03E00008 */ jr $ra\n'
                  '/* 8 80000008 00000000 */ nop\n')
    assert repairs.argument_reads(callee_asm) == {'a0', 'a1'}
    row = {'name': 'callee', 'matched_source': 'int callee(short x, short y) { return x+y; }'}
    monkeypatch.setattr(repairs, 'callees', lambda *args, **kwargs: [row])
    store = SimpleNamespace(all=lambda *args: [{'id': 2}])
    net = SimpleNamespace(project_store=lambda _: store, _asm_text=lambda *args: callee_asm)
    fn = {'id': 1, 'name': 'f'}
    candidates = repairs.call_variants(net, {'id': 1}, fn, source, 'typedef int s32;', asm)
    assert any(family == repairs.CALL and 'callee(x, 7)' in text and 'short x, short' in text
               for family, text in candidates)
    assert repairs.call_variants(net, {'id': 1}, fn, source, 'typedef int s32;', asm.replace('addiu $a1, $zero, 7', 'nop')) == []


MISSING_SOURCE = """u8 callee(void);
void f(u16 *list, u16 prev) {
    s32 t;
    u16 cur;
    cur = list[0];
    if (cur != prev) {
        t = cur << 4;
        if (callee()) {
            list[1] = t;
        }
    }
}
"""
MISSING_ASM = ("glabel f\n/* */ lhu $s4, 0x0($a0)\n/* */ andi $a0, $s4, 0xFFFF\n/* */ beq $a0, $v0, .L1\n"
               "/* */ sll $s1, $a0, 4\n/* */ jal callee\n/* */ nop\n.L1:\n/* */ jr $ra\n/* */ nop\n")
MISSING_CALLEE = "glabel callee\n/* */ beq $v1, $v0, .L2\n/* */ andi $v0, $a0, 0xFFFF\n/* */ jr $ra\n/* */ nop\n.L2:\n"


def _missing_net(listing, matched=()):
    def rows(sql, *_):
        if "matched_source" in sql:
            return [{"name": name} for name in matched]
        return [{"name": "callee", "vram": 0x80002000, "unit": None, "asm": listing}]
    return SimpleNamespace(project_store=lambda _: SimpleNamespace(all=rows))


def test_an_argument_the_unmatched_callee_reads_is_added_to_the_call_and_the_prototype():
    fn, proj = {"id": 1, "name": "f"}, {"id": 1, "arch": "mips"}
    children = repairs.missing_argument_variants(_missing_net(MISSING_CALLEE), proj, fn, MISSING_SOURCE, "", MISSING_ASM)
    assert {family for family, _ in children} == {repairs.MISSING} and repairs.MISSING in repairs.FAMILIES
    # the u16 values first (the target left an `andi ..., 0xFFFF` in $a0), the nearest of them before the others
    assert children[0][1] == MISSING_SOURCE.replace("callee(void)", "callee(u16)").replace("callee()", "callee(cur)")
    assert "callee(prev)" in children[1][1] and "u8 callee(u16);" in children[1][1]
    assert "callee(t)" in children[2][1] and "u8 callee(s32);" in children[2][1]
    # nothing when the callee writes $a0 first, has matched C (its C decides), or the processor has no reader
    writes = "glabel callee\n/* */ addiu $a0, $zero, 1\n/* */ jr $ra\n/* */ nop\n"
    assert repairs.missing_argument_variants(_missing_net(writes), proj, fn, MISSING_SOURCE, "", MISSING_ASM) == []
    assert repairs.missing_argument_variants(_missing_net(MISSING_CALLEE, ["callee"]), proj, fn, MISSING_SOURCE, "",
                                             MISSING_ASM) == []
    assert repairs.missing_argument_variants(_missing_net(MISSING_CALLEE), {"id": 1, "arch": "x86"}, fn,
                                             MISSING_SOURCE, "", MISSING_ASM) == []


DROPPED_SOURCE = """extern void *alloc(s32);
extern void clear();
extern void fill(void);
void f(u16 id) {
    u8 *grid;
    s32 *names;
    s32 count;
    grid = alloc(8);
    clear();
    names = alloc(4);
    count = id;
    clear();
    fill();
}
"""


def test_an_argument_the_matched_callee_takes_is_added_to_every_call_that_dropped_it(monkeypatch):
    matched = {"clear": "void clear(void *p) { *(u8 *)p = 0; }", "fill": "s32 seen;\nvoid fill(u16 n) { seen = n; }",
               "alloc": "void *alloc(s32 size) { return 0; }"}
    monkeypatch.setattr(repairs, "callees", lambda *_a, **_k: [{"name": n, "matched_source": c} for n, c in matched.items()])
    net, fn = SimpleNamespace(is_rom=lambda _: True), {"id": 1, "name": "f", "asm": "f:"}
    children = repairs.variants(net, {"id": 1, "arch": "arm"}, fn, DROPPED_SOURCE, "")
    assert {family for family, _ in children} == {repairs.DROPPED} and repairs.DROPPED in repairs.FAMILIES
    # each call takes the nearest value of the parameter's kind: a pointer for `void *`, a number for u16
    first = children[0][1]
    assert "grid = alloc(8);\n    clear(grid);" in first and "count = id;\n    clear(names);\n    fill(id);" in first
    assert "extern void clear(void *);" in first and "extern void fill(u16);" in first
    assert any("clear(names);\n    fill(count);" in text for _, text in children)
    assert len(children) <= repairs.DROPPED_CHILDREN and all("alloc(8)" in text for _, text in children)
    # a callee whose C takes what the call passes, or is not matched, gives nothing
    matched.update(clear="void clear(void) {}", fill="void fill(void) {}")
    assert repairs.variants(net, {"id": 1, "arch": "arm"}, fn, DROPPED_SOURCE, "") == []


def test_the_prototype_is_only_changed_where_the_source_owns_it():
    add = repairs.add_argument
    assert add("s32 g(s32);\nvoid f(s32 a) { g(a); }\n", "f", "g", 0, "a", "s32") == (
        "s32 g(s32, s32);\nvoid f(s32 a) { g(a, a); }\n")
    # the header owns the prototype: a second declaration here would contradict it
    assert add("void f(s32 a) { g(); }\n", "f", "g", 0, "a", "s32", header="s32 g(void);\n") is None
    assert add("void f(s32 a) { g(); }\n", "f", "g", 0, "a", "s32") == "void f(s32 a) { g(a); }\n"
    assert add("s32 g(void);\nvoid f(s32 a) { g(); }\n", "f", "g", 1, "a", "s32") is None  # no such call


def test_typed_draft_requires_independent_consistent_field_reads():
    source = ('int f(void *p) { return M2C_FIELD(p, short *, 0) + '
              'M2C_FIELD(p, int *, 4); }')
    first = structs.FieldGuess(0, 2, 's', {1, 2}, {})
    second = structs.FieldGuess(4, 4, 's', {1, 2}, {})
    layout = structs.Layout(0, [first, second], {1, 2}, [], [])
    found = SimpleNamespace(type_of=lambda key: 0 if key == (structs.ARGUMENT, 1, 0) else None,
                            layout=lambda _: layout)
    net = SimpleNamespace(structs=lambda _: found)
    fn, proj = {'name': 'f', 'vram': 1}, {'arch': 'mips'}
    [(family, text)] = repairs.record_variants(net, proj, fn, source)
    assert family == repairs.RECORD and 'short field_0' in text and 'int field_4' in text
    second.functions = {1}
    assert not repairs.record_variants(net, proj, fn, source)
    second.functions = {1, 2}
    second.kind = 'u'
    assert not repairs.record_variants(net, proj, fn, source)


def test_handoff_survives_reload_and_expires_when_the_draft_or_build_changes(monkeypatch):
    net = setup(monkeypatch)
    fn, proj = dict(net.function()), net.project_row('game')
    source = fn['best_source']
    monkeypatch.setattr(experiment_evidence, 'build_scope', lambda *_: 'build1')
    assert not deep_handoff.save(net, proj, fn, source, rows(2, 4))
    for n in range(3):
        experiment_evidence.record(net, fn, experiment_evidence.scope(net, proj, fn),
                                   'frame', source, source+str(n), 40, 40, 'same', 'same', 1)
    assert deep_handoff.save(net, proj, fn, source, rows(2, 4))
    hint = deep_handoff.brief(net, proj, fn, source)
    assert '3 tried, 3 same output' in hint and 'ordinary judge' in hint
    assert len(deep_handoff.smallest_block(rows(2, 4), 'mips')) < len(rows(2, 4))
    assert not deep_handoff.brief(net, proj, {**fn, 'best_source': source+' '}, source+' ')
    monkeypatch.setattr(experiment_evidence, 'build_scope', lambda *_: 'build2')
    assert not deep_handoff.brief(net, proj, fn, source)


def test_stride_candidates_reach_cross_function_priority_queue(monkeypatch):
    from decomprepair.array_stride_repairs import FAMILY

    source = 'extern unsigned short table[];\nint f(int i) { return table[i * 6]; }'
    ops = ['sll $t0, $a0, 1', 'addu $t0, $t0, $a0', 'sll $t0, $t0, 2',
           'lui $t1, %hi(table)', 'addu $t1, $t1, $t0', 'lhu $v0, %lo(table)($t1)']
    asm = '\n'.join(f'/* {i*4:X} {0x80000000+i*4:08X} 00000000 */ {op}' for i, op in enumerate(ops))
    net = SimpleNamespace(is_rom=lambda proj: True, _asm_text=lambda fn, proj: asm)
    fn, proj = {'name': 'f', 'asm': asm}, {'arch': 'mips'}
    monkeypatch.setattr(repairs, 'record_variants', lambda *args: [])
    monkeypatch.setattr(repairs, 'call_variants', lambda *args: [])
    [(family, candidate)] = repairs.variants(net, proj, fn, source, '')
    assert family == FAMILY and family in repairs.FAMILIES
    assert 'padding[10]' in candidate


def test_a_last_argument_the_callee_cannot_use_is_dropped():
    """The `addiu $a1` in a branch's delay slot was for the call below; the callee writes $a1 before anything reads it."""
    fn, proj = {"id": 1, "name": "f"}, {"id": 1, "arch": "mips"}
    source = "void callee(u32, s32);\nvoid f(u32 x) {\n    callee(x, 3);\n}\n"
    ignores = "glabel callee\n lui $a1, 0x8000\n sw $a0, 0($a1)\n jal other\n nop\n jr $ra\n nop\n"
    children = repairs.surplus_argument_variants(_missing_net(ignores), proj, fn, source, "")
    assert children == [(repairs.SURPLUS, "void callee(u32);\nvoid f(u32 x) {\n    callee(x);\n}\n")]
    for reads in ("glabel callee\n addu $v0, $a1, $zero\n jr $ra\n nop\n", "glabel callee\n jal other\n nop\n jr $ra\n nop\n"):
        assert repairs.surplus_argument_variants(_missing_net(reads), proj, fn, source, "") == []
