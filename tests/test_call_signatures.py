"""call_signatures (the skill's signatures.py): a saved best's calls against the callees' matched C, the header and
the target's call sites, printed after a claim."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import hosted_judge
from decompnet.app import call_signatures as cs
from tests.test_hosted import project

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts"

SOURCE = """
s32 helper(s32, void *);
void tick(void);
s16 get(void);
void f(Entity *e) {
    helper(e->id, sCursor);   /* m2c's guess: $a1 still held the cursor */
    tick();
    get();
    if (e) { x = tick(); }
}
"""
ASM = """glabel f
/* 0 80001000 */ addiu $sp, $sp, -0x18
/* 4 80001004 */ lw $a0, 0x0($a0)
/* 8 80001008 */ jal helper
/* C 8000100C */ lui $a1, 0x8000
/* 10 80001010 */ jal tick
/* 14 80001014 */ nop
/* 18 80001018 */ jal get
/* 1C 8000101C */ nop
/* 20 80001020 */ sw $v0, 0x10($sp)
/* 24 80001024 */ jr $ra
/* 28 80001028 */ nop
"""
CALLEES = {"helper": "s32 helper(s32 id) {\n    return id + 1;\n}\n", "tick": "void tick(void) {\n}\n"}


def kinds(findings):
    return {(f["kind"], f["callee"]) for f in findings}


def test_an_arity_mismatch_does_not_claim_which_argument_is_extra():
    unset = ASM.replace("lui $a1, 0x8000", "nop")
    found = cs.check("f", SOURCE, "", CALLEES, {"c": "void c(void) { f(1, 2); }"}, unset)
    assert ("extra-argument", "helper") in kinds(found)
    stray = next(f for f in found if f["kind"] == "extra-argument")
    assert "does not identify which source argument is extra" in stray["text"] and stray["line"] == 2
    assert "drop `sCursor`" not in stray["text"]
    assert ("prototype", "helper") in kinds(found)  # the header/source prototype disagrees with the matched C
    assert ("void-result-used", "tick") in kinds(found)
    assert ("result-unused", "get") in kinds(found)  # the target stores $v0 after `jal get`
    assert ("own-prototype", "f") in kinds(found)  # its matched caller passes two


def test_an_argument_the_target_loads_for_the_call_is_not_advised_away():
    found = cs.check("f", SOURCE, "", CALLEES, {}, ASM)  # `lui $a1` sits in helper's delay slot
    assert ("extra-argument", "helper") not in kinds(found)
    kept = next(f for f in found if f["kind"] == "extra-argument-loaded")
    assert "the target sets $a1 just before the call" in kept["text"]
    assert "do not identify which source argument is extra" in kept["text"]
    assert "drop" not in kept["text"]


def test_a_fifth_argument_the_target_stores_to_the_outgoing_area_is_not_advised_away():
    # A loader passes a fifth argument at 0x10($sp) that the callee's matched C never reads: the exact caller passes it
    # (an N64 race setup, 191 instructions, 0 with it).
    source = "void *find(u8 *, s16 *, s8, s8, s32);\nvoid f(void) {\n    s16 sp18;\n    find(0, &sp18, 0, 0, 1);\n}\n"
    callees = {"find": "void *find(u8 *name, s16 *out, s8 lo, s8 hi) { return 0; }"}
    asm = ("glabel f\n/* */ addiu $a1, $sp, 0x18\n/* */ addu $a0, $zero, $zero\n/* */ addiu $v0, $zero, 0x1\n"
           "/* */ sw $v0, 0x10($sp)\n/* */ addu $a2, $zero, $zero\n/* */ jal find\n/* */ addu $a3, $zero, $zero\n"
           "/* */ jr $ra\n/* */ nop\n")
    assert cs.call_sites(asm)[0]["set_args"] == [0, 1, 2, 3, 4]
    found = cs.check("f", source, "", callees, {}, asm)
    assert ("extra-argument", "find") not in kinds(found)
    kept = next(f for f in found if f["kind"] == "extra-argument-loaded")
    assert "the target sets 0x10($sp) just before the call" in kept["text"]
    plain = asm.replace("/* */ sw $v0, 0x10($sp)\n", "")
    assert ("extra-argument", "find") in kinds(cs.check("f", source, "", callees, {}, plain))


def test_the_target_call_site_reads_argument_registers_and_the_result():
    sites = cs.call_sites(ASM)
    assert [(s["callee"], s["arg_regs"], s["result"]) for s in sites] == [
        ("helper", 2, False), ("tick", 0, False), ("get", 0, True)]  # a delay slot of the jal before never counts
    assert cs.entry_params(ASM) == 1
    missing = cs.check("g", "void h(s32, s32);\nvoid g(void) {\n    h(1);\n}\n", "", {}, {},
                       "glabel g\n/* */ li $a0, 1\n/* */ jal h\n/* */ li $a1, 2\n/* */ jr $ra\n/* */ nop\n")
    assert ("target-argument", "h") in kinds(missing) and "$a1" in missing[0]["text"]


def test_a_result_read_in_the_next_calls_delay_slot_is_read():
    """A collision walk's `start = first(0); end = last(0);`: the first result is copied in the second jal's delay
    slot and the second's in the third's. Both were reported as "overwritten unread" (call it as a statement)."""
    asm = """glabel w
/* */ addu $a0, $zero, $zero
/* */ jal first
/* */ nop
/* */ addu $a0, $zero, $zero
/* */ jal last
/* */ addu $s0, $v0, $zero
/* */ addiu $a0, $zero, 0x12D
/* */ jal find
/* */ sw $v0, 0x30($sp)
/* */ jal other
/* */ nop
/* */ jal again
/* */ nop
/* */ jr $ra
/* */ nop
"""
    assert [(s["callee"], s["result"]) for s in cs.call_sites(asm)] == [
        ("first", True), ("last", True), ("find", False), ("other", False), ("again", None)]
    source = "void w(void) {\n    s = first(0);\n    e = last(0);\n    find(0x12D);\n    other();\n}\n"
    assert not {k for k in kinds(cs.check("w", source, "", {}, {}, asm)) if k[0] == "result-unread"}


def test_a_void_wrapper_can_forward_a_value_in_a_callers_delay_slot():
    source = "void caller(void) {\n    value = wrapper();\n    consume();\n}\n"
    callees = {"wrapper": "void wrapper(void) {\n    make_value();\n}\n"}
    asm = """glabel caller
/* */ jal wrapper
/* */ nop
/* */ jal consume
/* */ sw $v0, 0($s0)
/* */ jr $ra
/* */ nop
"""
    found = cs.check("caller", source, callee_sources=callees, asm=asm)
    assert [(item["kind"], item["callee"]) for item in found] == [("void-result-read", "wrapper")]
    assert "Keep the result" in found[0]["text"] and "$v0" in found[0]["text"]


def test_a_void_result_conflict_without_a_confirmed_read_asks_for_verification():
    source = "void caller(void) {\n    value = wrapper();\n}\n"
    callees = {"wrapper": "void wrapper(void) {\n    make_value();\n}\n"}
    overwritten = """glabel caller
/* */ jal wrapper
/* */ nop
/* */ addu $v0, $zero, $zero
/* */ jr $ra
/* */ nop
"""
    unpaired = overwritten.replace("jal wrapper", "jal another")
    for asm in ("", overwritten, unpaired):
        found = cs.check("caller", source, callee_sources=callees, asm=asm)
        assert [(item["kind"], item["callee"]) for item in found] == [("void-result-used", "wrapper")]
        assert "Verify the target call site" in found[0]["text"] and "drop" not in found[0]["text"]


def test_a_float_result_is_not_judged_by_v0():
    """A dot product returns f32 in $f0: the target overwriting $v0 after the call does not make the used result
    "unread" (a ray test got six such findings, each telling the agent to drop a result it needs)."""
    asm = """glabel w
/* */ jal dot
/* */ nop
/* */ addiu $v0, $zero, 1
/* */ jal ival
/* */ nop
/* */ addiu $v0, $zero, 1
/* */ jr $ra
/* */ nop
"""
    source = "void w(void) {\n    d = dot(a, b);\n    k = ival();\n}\n"
    found = cs.check("w", source, "f32 dot(f32 *, f32 *);\ns32 ival(void);\n", {}, {}, asm)
    assert [(f["kind"], f["callee"]) for f in found] == [("result-unread", "ival")]


def test_return_width_from_the_header_against_the_matched_definition():
    found = cs.check("f", "void f(void) {\n    x = get();\n}\n", "s32 get(void);\nu32 put(void);",
                     {"get": "s16 get(void) {\n    return 1;\n}\n"})
    assert [f["kind"] for f in found] == ["return-type"] and "Declare `s16`" in found[0]["text"]
    assert not cs.return_differs("s32", "u32") and not cs.return_differs("f32", "float")
    assert not cs.return_differs("M2C_UNK", "s16") and not cs.return_differs("s32", "void")
    assert cs.return_differs("s32", "u8") and cs.return_differs("int", "f32")


def test_a_callee_with_an_array_pointer_or_function_pointer_parameter_still_has_its_arity():
    """A loader passed a 4th argument to a matched callee declared `(Model *m, s8 (*box)[4], Tri *tri)`: the
    parenthesised parameter hid the definition, so the stray argument (the whole 120-point difference) went unnamed."""
    callee = {"draw": "void draw(Model *m, s8 (*box)[4], Tri *tri) {\n    m->x = 1;\n}\n",
              "each": "void each(void (*cb)(s32, s32), s32 n) {\n    cb(n, n);\n}\n"}
    source = ("void draw(u8 *, s32, s32, s32);\nvoid each(void *, s32);\n"
              "void f(u8 *buf, s32 count) {\n    draw(buf, 1, 2, count);\n    each(0, 1);\n}\n")
    found = cs.check("f", source, "", callee)
    assert ("extra-argument", "draw") in kinds(found) and ("prototype", "draw") in kinds(found)
    assert "Do not assume the trailing argument should be dropped" in next(
        f for f in found if f["kind"] == "extra-argument")["text"]
    assert not any(f["callee"] == "each" for f in found)  # two parameters, two arguments
    assert cs.prototypes(callee["draw"])["draw"]["params"] == 3
    assert "cb" not in cs.prototypes(callee["each"])  # the call inside the body is not a declaration


def test_a_clean_function_says_so():
    found = cs.check("f", "void tick(void);\nvoid f(void) {\n    tick();\n}\n", "", CALLEES)
    assert found == [] and "every call agrees" in cs.render(found)[0]
    assert "not defined" in cs.render(cs.check("zz", SOURCE))[0]


def test_the_worker_reads_callees_and_callers_from_the_project(tmp_path):
    net = project(tmp_path)
    store = net.project_store(1)
    with store.tx() as db:
        db.execute("UPDATE functions SET best_source=?, asm=? WHERE name='f1'",
                   ("void f2(void);\nvoid f1(void) {\n    f2(3);\n}\n", "glabel f1\n/* */ jal func_80001200\n/* */ nop\n"))
        db.execute("UPDATE functions SET status='matched', matched_source='void f2(void) {\n}\n' WHERE name='f2'")
    reply = hosted_judge.signatures_report(net, {"slug": "game", "name": "f1"})
    assert ("extra-argument", "f2") in kinds(reply["findings"]) and "drop `3`" in reply["text"]
    assert "no saved best" in hosted_judge.signatures_report(net, {"slug": "game", "name": "f3"})["error"]


UNPASSED = """u8 callee(void);
s32 other(s32);
void f(u16 *list, u16 prev) {
    u16 cur;
    s32 t;
    cur = list[0];
    if (cur != prev) {
        t = cur << 4;
        if (callee()) {
            other(t);
        }
    }
}
"""
UNPASSED_ASM = """glabel f
/* 0 80001000 */ lhu $s4, 0x0($a0)
/* 4 80001004 */ andi $a0, $s4, 0xFFFF
/* 8 80001008 */ andi $v0, $a1, 0xFFFF
/* C 8000100C */ beq $a0, $v0, .L80001030
/* 10 80001010 */ sll $s1, $a0, 4
/* 14 80001014 */ jal callee
/* 18 80001018 */ nop
/* 1C 8000101C */ beqz $v0, .L80001030
/* 20 80001020 */ nop
/* 24 80001024 */ jal other
/* 28 80001028 */ move $a0, $s1
.L80001030:
/* 30 80001030 */ jr $ra
/* 34 80001034 */ nop
"""
READS_A0 = "glabel callee\n/* */ beq $v1, $v0, .L1\n/* */ andi $v0, $a0, 0xFFFF\n/* */ jr $ra\n/* */ nop\n.L1:\n"
WRITES_A0 = "glabel callee\n/* */ addiu $a0, $zero, 1\n/* */ jr $ra\n/* */ addu $v0, $a0, $zero\n"


def test_an_unmatched_callee_that_reads_a0_called_with_no_arguments():
    # A list drawer's `callee()` (m2c: `s32 callee(void)`) was three register rows from exact for hours: the target
    # sets nothing at the `jal` (the compare's zero-extension already sat in $a0), the callee had no matched C, and
    # the check said every call agreed. The callee's own code reads $a0 first: 615 -> 0 with `callee(cur)`.
    from decompnet import arch
    mips = arch.get("mips")
    found = cs.check("f", UNPASSED, "", {}, {}, UNPASSED_ASM, callee_asm={"callee": READS_A0}, processor=mips)
    [finding] = [f for f in found if f["kind"] == "callee-reads-argument"]
    assert finding["callee"] == "callee" and finding["registers"] == ["$a0"]
    assert "callee reads $a0: missing argument 1" in finding["text"]
    assert "`andi $a0, $s4, 0xFFFF` (a `u16` value)" in finding["text"]  # the candidate, from the caller's target
    assert "callee reads $a0: missing argument 1" in "\n".join(cs.render(found))
    # a callee that writes $a0 before reading it takes nothing from it
    assert cs.check("f", UNPASSED, "", {}, {}, UNPASSED_ASM, callee_asm={"callee": WRITES_A0}, processor=mips) == []
    # a call that already passes it, and a varargs or locally defined callee, are left alone
    passed = UNPASSED.replace("callee(void)", "callee(u16)").replace("callee()", "callee(cur)")
    assert cs.check("f", passed, "", {}, {}, UNPASSED_ASM, callee_asm={"callee": READS_A0}, processor=mips) == []
    varargs = UNPASSED.replace("callee(void)", "callee(...)")
    assert cs.unpassed_arguments("f", varargs, "", {}, UNPASSED_ASM, None, {"callee": READS_A0}, mips) == []


def test_a_callee_with_matched_c_keeps_the_matched_check():
    from decompnet import arch
    matched = {"callee": "u8 callee(u16 id) {\n    return id;\n}\n"}
    found = cs.check("f", UNPASSED, "", matched, {}, UNPASSED_ASM, callee_asm={"callee": READS_A0},
                     processor=arch.get("mips"))
    assert ("missing-argument", "callee") in kinds(found)
    assert "callee-reads-argument" not in {f["kind"] for f in found}


def test_another_processor_gives_no_verdict_on_a_callees_code():
    from decompnet import arch
    for other in ("x86", "ppc", "arm", None):
        assert cs.check("f", UNPASSED, "", {}, {}, UNPASSED_ASM, mips=False, callee_asm={"callee": READS_A0},
                        processor=arch.get(other)) == []
    assert cs.check("f", UNPASSED, "", {}, {}, UNPASSED_ASM, callee_asm={"callee": READS_A0}) == []  # no reader named


def test_the_worker_reads_an_unmatched_callees_listing(tmp_path):
    net = project(tmp_path)
    store = net.project_store(1)
    source = "u8 f2(void);\nvoid f1(void) {\n    if (f2()) {\n    }\n}\n"
    with store.tx() as db:
        db.execute("UPDATE functions SET best_source=?, asm=? WHERE name='f1'",
                   (source, "glabel f1\n/* */ andi $a0, $s4, 0xFF\n/* */ jal f2\n/* */ nop\n"))
        db.execute("UPDATE functions SET asm=? WHERE name='f2'", (READS_A0.replace("callee", "f2"),))
    reply = hosted_judge.signatures_report(net, {"slug": "game", "name": "f1"})
    assert "callee reads $a0: missing argument 1" in reply["text"] and "(a `u8` value)" in reply["text"]
    with store.tx() as db:  # once the callee is matched, its C decides (here: it takes one)
        db.execute("UPDATE functions SET status='matched', matched_source='u8 f2(u16 a) {\n}\n' WHERE name='f2'")
    reply = hosted_judge.signatures_report(net, {"slug": "game", "name": "f1"})
    assert "callee-reads-argument" not in {f["kind"] for f in reply["findings"]}
    assert ("missing-argument", "f2") in kinds(reply["findings"])


def test_setup_prints_signatures_after_a_claim():
    spec = importlib.util.spec_from_file_location("setup_for_signatures", SCRIPTS / "setup.py")
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    assert "signatures.py" in [script for script, _ in setup.ORIENT_SCRIPTS]
    assert (SCRIPTS / "signatures.py").exists()


def test_a_callee_called_by_its_old_address_name_is_read_by_address(tmp_path):
    # An effect spawner's saved best called `func_80015F0C(0)` after the project had renamed the callee to
    # `allocTextNodeObject(void)`: the source still linked, the lookup by name found no matched C and the stray `0` (its
    # `move $a0, $zero` in the jal's delay slot) went unreported; dropping it was 810 -> 610.
    net = project(tmp_path)
    store = net.project_store(1)
    vram = store.one("SELECT vram FROM functions WHERE name='f2'")["vram"]
    with store.tx() as db:
        db.execute("UPDATE functions SET best_source=? WHERE name='f1'",
                   (f"void func_{vram:08X}(s32);\nvoid f1(void) {{\n    func_{vram:08X}(0);\n}}\n",))
        db.execute("UPDATE functions SET status='matched', matched_source='void f2(void) {\n}\n' WHERE name='f2'")
    reply = hosted_judge.signatures_report(net, {"slug": "game", "name": "f1"})
    assert ("extra-argument", f"func_{vram:08X}") in kinds(reply["findings"]) and "drop `0`" in reply["text"]


WIDE_ASM = """glabel f
/* 0 80000000 27BDFFE8 */  addiu      $sp, $sp, -0x18
/* 4 80000004 8C840050 */  lw         $a0, 0x50($a0)
/* 8 80000008 8C460000 */  lw         $a2, 0x0($v0)
/* C 8000000C 0C000100 */  jal        send
/* 10 80000010 8C470004 */  lw         $a3, 0x4($v0)
/* 14 80000014 0C000200 */  jal        now
/* 18 80000018 00000000 */  nop
/* 1C 8000001C 00651823 */  subu       $v1, $v1, $a1
/* 20 80000020 3C020001 */  lui        $v0, 0x1
"""


def test_the_halves_of_a_64_bit_argument_are_one_value_not_an_extra_argument():
    callees = {"send": "s32 send(void *p, u64 size) {\n    return 0;\n}\n", "now": "typedef unsigned long long Ticks;\nTicks now(void) {\n    return D;\n}\n"}

    def found(call):
        return cs.check("f", f"void f(s32 *arg0, s32 *w) {{\n    s32 t;\n    {call};\n    t = now();\n}}\n", "", callees, {}, WIDE_ASM)
    split = [f for f in found("send(arg0[20], w[0], w[1])") if f["callee"] == "send"]
    assert [f["kind"] for f in split] == ["split-64bit-argument"] and "Pass `*(u64 *)w`" in split[0]["text"]
    split = found("send(arg0[20], M2C_FIELD(w, s32 *, 8), M2C_FIELD(w, s32 *, 0xC))")
    assert "Pass `*(u64 *)((char *)w + 0x8)`" in split[0]["text"]
    assert "the one `u64` value they come from" in found("send(arg0[20], w[0], w[3])")[0]["text"]  # not neighbours: no edit named
    # the 64-bit result is read through $v1: `now()` is used, though $v0 is overwritten
    assert not [f for f in found("send(arg0[20], *(u64 *)w)") if f["kind"] in ("result-unread", "extra-argument")]
    word = {**callees, "now": "s32 now(void) {\n    return D;\n}\n"}
    source = "void f(s32 *arg0, s32 *w) {\n    s32 t;\n    send(arg0[20], *(u64 *)w);\n    t = now();\n}\n"
    assert [f["kind"] for f in cs.check("f", source, "", word, {}, WIDE_ASM)] == ["result-unread"]  # a 32-bit result's $v0 is still judged


def test_a_float_parameter_declared_as_a_word_is_named_when_the_target_moves_a_float():
    callees = {"move": "void move(s32 id, f32 x) {\n    D = x;\n}\n"}
    source = "void move(s32, s32);\nvoid f(void) {\n    move(1, 0);\n}\n"
    asm = ("glabel f\nmtc1       $zero, $f0\naddiu      $a0, $zero, 0x1\nmfc1       $a1, $f0\njal        move\nnop\njr         $ra\nnop\n")
    found = cs.check("f", source, "", callees, {}, asm)
    assert [f["kind"] for f in found] == ["parameter-type"] and "argument 2 `s32` where its matched C has `f32`" in found[0]["text"]
    # a value that never was in a float register: callers are exact with either type
    assert not cs.check("f", source, "", callees, {}, asm.replace("mfc1       $a1, $f0", "lw         $a1, 0x4($v0)"))
    assert not cs.check("f", source.replace("s32, s32", "s32, f32"), "", callees, {}, asm)


def test_an_unmatched_leaf_that_reads_one_register_is_not_passed_three():
    """m2c read an IDO function's register copies as arguments; the list unlink it calls reads $a0 alone."""
    leaf = '\n'.join(['lw $t6, 0x0($a0)', 'lw $t7, 0x4($a0)', 'sw $t6, 0x0($t7)', 'jr $ra', 'nop'])
    source = 'void unlink(void *, s32, s32);\nvoid f(void *a) {\n    unlink(a, 1, 2);\n}\n'
    found = cs.check('f', source, callee_asm={'unlink': leaf})
    assert [(x['kind'], x['callee']) for x in found] == [('unread-argument', 'unlink')]
    # a callee that calls on may forward them
    wrapper = 'jal other\nnop\njr $ra\nnop'
    assert 'unread-argument' not in [x['kind'] for x in cs.check('f', source, callee_asm={'unlink': wrapper})]


def test_a_register_that_only_fed_another_argument_is_no_argument():
    """`lui $a3; ori $a3; ...; and $a1, $a1, $a3`: the mask, not a fourth argument (tarzan func_80020C40)."""
    asm = """glabel f
    lui $a3, (0x0FFFFFFF >> 16)
    ori $a3, $a3, (0x0FFFFFFF & 0xFFFF)
    lw $a1, 0($v1)
    move $a0, $v0
    jal g
    and $a1, $a1, $a3
    jr $ra
    nop
"""
    [site] = cs.call_sites(asm)
    assert site['spent_args'] == [3] and site['unread_args'] == [0, 1]
    source = 'void f(void) { g(p, q & 0x0FFFFFFF, 0x0FFFFFFF); }'
    found = cs.check('f', source, callee_sources={'g': 'void g(s32 a, s32 b) { }'}, asm=asm)
    assert [one['kind'] for one in found if one['callee'] == 'g'] == ['extra-argument']


def test_an_argument_the_matched_callee_does_not_take_but_only_the_call_reads():
    """The callee hands $a1 on without naming it: its matched C takes one (space-invaders func_80031DF4)."""
    asm = """glabel f
    lui $a1, %hi(D_800998EC)
    addiu $a1, $a1, %lo(D_800998EC)
    jal g
    lw $a0, 0($s0)
    jr $ra
    nop
"""
    found = cs.check('f', 'void f(void) { g(*p); }', callee_sources={'g': 'void g(s32 a) { }'}, asm=asm)
    assert [one['kind'] for one in found if one['callee'] == 'g'] == ['forwarded-argument']
    for takes in ('void *config', 's32 values[]', 'void (*done)(s32)'):  # (a pointer takes one register too)
        found = cs.check('f', 'void f(void) { g(&D_800998EC); }', callee_sources={'g': f'void g({takes}) {{ }}'}, asm=asm)
        assert [one['kind'] for one in found if one['callee'] == 'g'] == ['forwarded-argument'], takes


def test_a_forwarded_argument_is_seen_past_one_that_a_branch_hid():
    """$a2 is moved in the delay slot of the branch before the call, so only the $a3 past it is read as set for it."""
    asm = """glabel f
    bnez $v0, .L80000010
    move $a2, $a0
    nop
.L80000010:
    addiu $a0, $zero, -1
    lui $a3, 0xFF
    jal g
    addiu $a1, $zero, 0xBC
    jr $ra
    nop
"""
    [site] = cs.call_sites(asm)
    assert 3 in site['unread_args'] and 2 not in site['unread_args']
    found = cs.check('f', 'void f(void) { g(-1, 0xBC); }', callee_sources={'g': 'void g(s16 x, s16 y) { }'}, asm=asm)
    [lead] = [one for one in found if one['kind'] == 'forwarded-argument']
    assert '$a3' in lead['text']


def test_an_overlay_s_split_name_finds_the_renamed_callee_of_its_own_segment():
    """`func_8016DF24_code_8015C000` was renamed `advance` and matched: its old name in a draft went unchecked, because
    only a bare `func_8016DF24` was looked up by address. Another segment's function at that address is not it."""
    rows = [{'name': 'advance', 'vram': 0x8016DF24, 'unit': 'code_8015C000', 'matched_source': 's32 advance(void) { return 0; }'},
            {'name': 'other', 'vram': 0x8016DF24, 'unit': 'code_80240000', 'matched_source': 's32 other(s32 a) { return a; }'}]

    class Store:
        def all(self, sql, *args):
            return [] if 'name IN' in sql and 'vram IN' not in sql or 'vram' not in sql else rows
    store = Store()
    net = SimpleNamespace(project_store=lambda _id: store, _context=lambda *_: {'header': ''}, xrefs=lambda *_: {
        'called_by': {}, 'names': {0x80240000: 'f'}})  # (the callee's bank is not one of the references')
    fn = {'name': 'f', 'vram': 0x80240000, 'unit': 'u', 'asm': 'jal func_8016DF24_code_8015C000\n nop\n'}
    source = 'void f(void) { func_8016DF24_code_8015C000(1); }'
    found = hosted_judge.signatures_for(net, {'id': 1, 'arch': 'mips'}, fn, source)
    assert [(one['kind'], one['callee']) for one in found['findings']] == [('extra-argument', 'func_8016DF24_code_8015C000')]


def test_a_stack_argument_past_the_matched_callee_s_parameters_is_told_and_a_saved_register_is_not():
    """The callee never reads its sixth parameter, so its matched C has five; the target still stores it."""
    asm = """glabel f
    addiu $sp, $sp, -0x28
    sw $ra, 0x1C($sp)
    sw $s1, 0x18($sp)
    sw $s0, 0x14($sp)
    jal h
    nop
    li $s0, 0x400
    sw $zero, 0x10($sp)
    sw $s0, 0x14($sp)
    jal g
    nop
    lw $ra, 0x1C($sp)
    lw $s1, 0x18($sp)
    jr $ra
    nop
"""
    five = 'void g(s32 a, s32 b, s32 c, s32 d, s32 e) { }'
    source = 'void f(void) { h(); g(1, 2, 3, 4, 0); }'
    found = cs.check('f', source, callee_sources={'g': five}, asm=asm)
    [lead] = [one for one in found if one['kind'] == 'stack-argument']
    assert '0x14($sp)' in lead['text']
    # without the `li` and the store: what is left at 0x14($sp) is the prologue's save, which the epilogue loads back
    saved = asm.replace('    li $s0, 0x400\n    sw $zero, 0x10($sp)\n    sw $s0, 0x14($sp)\n', '    sw $zero, 0x10($sp)\n')
    saved = saved.replace('    lw $s1, 0x18($sp)\n', '    lw $s1, 0x18($sp)\n    lw $s0, 0x14($sp)\n')
    assert [one for one in cs.check('f', source, callee_sources={'g': five}, asm=saved) if one['kind'] == 'stack-argument'] == []
    assert cs.call_sites(saved)[0]['set_args'] == []  # (the prologue's saves are no arguments of h)


@pytest.mark.parametrize("pointer_count", [1, 4])
def test_live_leading_fp_guess_does_not_discard_a_real_pointer(pointer_count):
    params = ", ".join(f"float *p{i}" for i in range(pointer_count))
    args = ", ".join(["live_fp"] + [f"&v{i}" for i in range(pointer_count)])
    source = f"void f(void) {{ helper({args}); }}"
    matched = {"helper": f"void helper({params}) {{ p0[0] = 1; }}"}
    setup = "\n".join(f"move $a{i}, $s{i}" for i in range(pointer_count))
    asm = f"glabel f\nadd.s $f12, $f4, $f6\n{setup}\njal helper\nnop\n"
    found = cs.check("f", source, "", matched, {}, asm)
    finding = next(f for f in found if f["kind"] == "extra-argument")
    assert "leading floating-point value" in finding["text"]
    assert "does not identify which source argument is extra" in finding["text"]
    assert f"drop `&v{pointer_count - 1}`" not in finding["text"]
