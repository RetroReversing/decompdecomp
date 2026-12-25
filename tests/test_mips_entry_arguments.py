"""arch/mips_entry_arguments: the argument registers a function's own code reads before writing them, and the value
a caller already holds in one at a call (call_signatures' callee-reads check)."""
from decompnet import arch
from decompnet.arch import mips_entry_arguments as entry

READS_A0 = """glabel callee
/* 0 80002000 */ lui $v1, 0x800B
/* 4 80002004 */ lbu $v1, 0x2D94($v1)
/* 8 80002008 */ addiu $v0, $zero, 0x3
/* C 8000200C */ beq $v1, $v0, .L80002020
/* 10 80002010 */ andi $v0, $a0, 0xFFFF
/* 14 80002014 */ jr $ra
/* 18 80002018 */ nop
.L80002020:
/* 20 80002020 */ jr $ra
/* 24 80002024 */ addu $v0, $a1, $zero
"""


def test_a_register_read_before_it_is_written_is_a_parameter():
    found = entry.read(READS_A0)
    # $a1 is read only on the branch's other side: the walk follows one path, so it proves $a0 alone
    assert found == {"count": 1, "registers": ["$a0"], "evidence": {"$a0": "andi $v0, $a0, 0xFFFF"}}


def test_a_register_written_first_is_scratch():
    asm = "glabel g\n/* */ addiu $a0, $zero, 5\n/* */ addu $v0, $a0, $a0\n/* */ jr $ra\n/* */ nop\n"
    assert entry.read(asm)["count"] == 0
    # `lw $a0, 0($a0)` reads the incoming $a0 before it replaces it
    assert entry.read("lw $a0, 0x0($a0)\njr $ra\nnop\n")["registers"] == ["$a0"]


def test_the_walk_follows_fall_through_and_stops_at_a_call():
    asm = ("glabel g\n/* */ beqz $v0, .Lx\n/* */ nop\n/* */ bnel $v0, $zero, .Lx\n/* */ addu $v0, $a2, $zero\n"
           "/* */ addu $v1, $a1, $zero\n/* */ jal other\n/* */ move $s0, $a0\n/* */ addu $v0, $a3, $zero\n.Lx:\n")
    found = entry.read(asm)
    # $a1 after two conditional branches; $a0 in the call's delay slot; not $a2 (a branch-likely's slot is annulled
    # on the path that falls through) and not $a3 (after a call the argument registers are the callee's leftovers)
    assert found["registers"] == ["$a0", "$a1"] and found["count"] == 2


def test_home_stores_count_unless_the_function_homes_its_variable_arguments():
    homed = "addiu $sp, $sp, -0x18\nsw $a0, 0x18($sp)\nsw $a1, 0x1C($sp)\njal other\nnop\n"
    assert entry.read(homed)["count"] == 2
    varargs = ("addiu $sp, $sp, -0x20\nsw $a1, 0x24($sp)\nsw $a2, 0x28($sp)\nsw $a3, 0x2C($sp)\n"
               "lbu $v0, 0x0($a0)\njal other\nnop\n")
    assert entry.read(varargs) == {"count": 1, "registers": ["$a0"], "evidence": {"$a0": "lbu $v0, 0x0($a0)"}}
    every = "sw $a0, 0x0($sp)\nsw $a1, 0x4($sp)\nsw $a2, 0x8($sp)\nsw $a3, 0xC($sp)\njr $ra\nnop\n"
    assert entry.read(every)["count"] == 0  # no verdict rather than four parameters


def test_float_arguments_and_an_empty_listing():
    assert entry.read("add.s $f0, $f12, $f14\njr $ra\nnop\n") == {
        "count": 2, "registers": ["$f12", "$f14"],
        "evidence": {"$f12": "add.s $f0, $f12, $f14", "$f14": "add.s $f0, $f12, $f14"}}
    assert entry.read("mtc1 $a1, $fa0\njr $ra\nnop\n")["registers"] == ["$a1"]  # $f12 written, not read
    assert entry.read("")["count"] == 0


CALLER = """glabel f
.L80001000:
/* 0 80001000 */ lhu $s4, 0x0($v0)
/* 4 80001004 */ andi $a0, $s4, 0xFFFF
/* 8 80001008 */ beq $a0, $v0, .L80001040
/* C 8000100C */ sll $v1, $a0, 4
/* 10 80001010 */ sw $s6, 0x0($v1)
/* 14 80001014 */ jal callee
/* 18 80001018 */ sw $zero, 0x4($v1)
/* 1C 8000101C */ jal callee
/* 20 80001020 */ nop
/* 24 80001024 */ move $a0, $s0
.L80001028:
/* 28 80001028 */ jal callee
/* 2C 8000102C */ lbu $a1, 0x0($s1)
.L80001040:
"""


def test_what_a_caller_holds_in_an_argument_register_at_a_call():
    first, second, third = entry.holders(CALLER)
    # back over the conditional branch (the call is reached only by falling through it), up to the label
    assert first == {"callee": "callee", "held": {"$a0": {"instruction": "andi $a0, $s4, 0xFFFF", "ctype": "u16"}}}
    assert second["held"] == {}  # the call before clobbered the argument registers
    assert third["held"] == {"$a1": {"instruction": "lbu $a1, 0x0($s1)", "ctype": "u8"}}  # a label: $a0 is another path's


def test_only_mips_has_the_readers():
    assert arch.get("mips").entry_arguments is entry.read
    assert arch.get("mips").call_argument_holders is entry.holders
    for other in ("x86", "ppc", "arm", None):
        assert arch.get(other).entry_arguments is None and arch.get(other).call_argument_holders is None
