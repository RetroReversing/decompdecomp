"""The "Inline asm" type (asm_type.py): read from the source by the database itself, whoever writes it; and the forms
of ARM and Thumb code an agent's evidence may name (arch/arm_forms.py). No compiler needed."""
import json
import struct

import pytest

from decompnet import asm_evidence, asm_type
from decompnet.arch import arm_forms, asm_forms
from decompnet.store import SCHEMA_STAMP, Store

PLAIN = "int f(void) { return g(); }"
DELAY = '#define WAIT() asm("nop\\n\\tnop")'


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "decomp.db")
    with store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,arch,root,config) VALUES(1,'g','G','mips','','{}')")
        db.execute("INSERT INTO context_versions(project_id,unit,version,header,created_at) VALUES(1,'',1,?,0)", (DELAY,))
        for i in range(1, 5):
            db.execute("INSERT INTO functions(id,project_id,name,target,n_insns,size) VALUES(?,1,?,?,10,40)", (i, f"f{i}", bytes(40)))
    return store


def _types(store):
    return [r["inline_asm"] for r in store.all("SELECT inline_asm FROM functions ORDER BY id")]


def _match(db, i, source):
    db.execute("UPDATE functions SET status='matched',matched_source=? WHERE id=?", (source, i))


def test_every_writer_of_a_match_gets_the_type_from_the_source(store):
    with store.tx() as db:
        _match(db, 1, PLAIN)
        _match(db, 2, 'void f(void) { g(); asm("nop"); }')
        _match(db, 3, "void f(void) { g(); WAIT(); }")  # hidden in the shared header
    assert _types(store) == [0, 1, 2, 0]
    totals = store.one("SELECT * FROM project_totals WHERE project_id=1")
    assert (totals["total"], totals["matched"], totals["inline_asm"], totals["inline_asm_bytes"]) == (4, 1, 2, 80)
    with store.tx() as db:
        _match(db, 2, PLAIN)  # plain C found later
        db.execute("UPDATE functions SET status='open',matched_source=NULL WHERE id=3")
    assert _types(store) == [0, 0, 0, 0]
    totals = store.one("SELECT * FROM project_totals WHERE project_id=1")
    assert (totals["matched"], totals["inline_asm"], totals["inline_asm_bytes"]) == (2, 0, 0)


def test_nobody_can_say_it_instead_of_the_source(store):
    with store.tx() as db:
        db.execute("UPDATE functions SET status='matched',matched_source=?,inline_asm=0 WHERE id=1",
                   ('void f(void) { g(); asm("nop"); }',))
        db.execute("UPDATE functions SET status='matched',matched_source=?,inline_asm=7 WHERE id=2", (PLAIN,))
    assert _types(store)[:2] == [1, 0]


def test_matches_from_before_get_the_type_once(tmp_path, store):
    with store.tx() as db:
        _match(db, 1, 'void f(void) { g(); asm("nop"); }')
        _match(db, 2, PLAIN)
        # as an older version left it
        db.execute("UPDATE functions SET inline_asm=0")
        db.execute("DELETE FROM settings WHERE key IN (?,?)", (asm_type.READ, SCHEMA_STAMP))
    assert _types(store)[0] == 0
    again = Store(tmp_path / "decomp.db")
    assert _types(again) == [1, 0, 0, 0]
    assert again.one("SELECT matched,inline_asm FROM project_totals WHERE project_id=1")["inline_asm"] == 1


# --------------------------------------------------------------------------------------------- ARM and Thumb's forms

NOP, STILL, PUSH, POP, BL = 0x46C0, 0x1C1B, 0xB401, 0xBC01, (0xF000, 0xF800)
CALL_RAM = (0x1C31, 0x9800, 0x467A, 0x3205, 0x4696, 0x4708, NOP)  # adds r1,r6,#0; ldr r0,[sp]; mov r2,pc; ...
KEEP = (0x4660, PUSH, *BL, POP, 0x4684)  # mov r0, ip; push {r0}; bl; pop {r0}; mov ip, r0


def _ops(*halves):
    body = (0xB510, *halves, 0xBC10, 0xBC01, 0x4700)  # push {r4, lr} ... pop {r4}; pop {r0}; bx r0
    return arm_forms.read(struct.pack(f"<{len(body)}H", *body), True, {}, "f")


def test_a_delay_is_instructions_that_change_nothing():
    ops = _ops(STILL, NOP, NOP, NOP, 0x2001)
    assert arm_forms.forms(arm_forms.NO_EFFECT, ops, [1, 2, 3, 4]) == {("no_effect", "mov rN, rN"), ("no_effect", "nop")}
    with pytest.raises(ValueError, match="does something"):
        arm_forms.forms(arm_forms.NO_EFFECT, ops, [4, 5])


def test_a_call_that_makes_its_own_return_address():
    ops = _ops(*CALL_RAM)
    assert arm_forms.forms(arm_forms.PC_CALL, ops, list(range(1, 8)))
    with pytest.raises(ValueError, match="no return address"):
        arm_forms.forms(arm_forms.PC_CALL, ops, [1, 2])
    ops = _ops(0x2001, *CALL_RAM[2:])  # movs r0, #1 is ordinary C
    with pytest.raises(ValueError, match="no part of the call"):
        arm_forms.forms(arm_forms.PC_CALL, ops, list(range(1, 7)))


def test_a_register_kept_around_one_call():
    ops = _ops(0x2101, *KEEP)
    assert arm_forms.forms(arm_forms.SAVED_AROUND_CALL, ops, [2, 3, 5, 6])
    with pytest.raises(ValueError, match="push before the call and the pop after"):
        arm_forms.forms(arm_forms.SAVED_AROUND_CALL, ops, [0, 7])  # the function's own entry and exit
    with pytest.raises(ValueError, match="no call between"):
        arm_forms.forms(arm_forms.SAVED_AROUND_CALL, _ops(0x2101, PUSH, 0x2001, POP, 0x2001), [2, 4])
    plain = arm_forms.occurs(_ops(*BL), None)
    assert not {reason for reason, _ in plain} - {"never_emitted"}  # an ordinary function proves none of them


def test_a_register_c_cannot_name():
    ops = _ops(0x4678, 0x2001)  # mov r0, pc
    assert arm_forms.forms(arm_forms.SPECIAL_REGISTER, ops, [1])
    with pytest.raises(ValueError, match="no register C can't name"):
        arm_forms.forms(arm_forms.SPECIAL_REGISTER, ops, [2])


def _code(*halves, pool=0x03001000):
    """The halves, then (on a word) one pool word."""
    body = (*halves, *([NOP] if len(halves) % 2 else []))
    return arm_forms.read(struct.pack(f"<{len(body)}HI", *body, pool), True, {}, "f")


def _bx(ops, i=None):
    """The form of the `bx` at `i` (the first one)."""
    i = next(n for n, op in enumerate(ops) if op.name == "bx") if i is None else i
    (_, form), = arm_forms.forms("never_emitted", ops, [i])
    return form


def test_a_jump_to_a_constant_address_is_no_return():
    # push {lr}; movs r0, #32; ldr r2, =0x3001000; bx r2; pop {r0}; bx r0
    jump = _code(0xB500, 0x2020, 0x4A01, 0x4710, 0xBC01, 0x4700)
    assert jump[2].text == "ldr r2, =0x3001000"
    assert _bx(jump) == arm_forms.JUMP_AWAY
    assert _bx(jump, 5) == "bx R"
    plain = arm_forms.occurs(_ops(0x2001, *BL), None)  # every interworking function returns with a bx
    assert ("never_emitted", "bx R") in plain and ("never_emitted", arm_forms.JUMP_AWAY) not in plain
    assert ("never_emitted", arm_forms.JUMP_AWAY) in arm_forms.occurs(jump, None)  # C that has the jump disproves it


@pytest.mark.parametrize("halves", [
    (0xB500, 0x6802, 0x4710, 0xBC01, 0x4700, NOP),          # ldr r2, [r0]: an address from memory
    (0xB500, 0x4A02, 0x6812, 0x4710, 0xBC01, 0x4700),       # ldr r2, =p; ldr r2, [r2]: a pointer kept at a constant address
    (0xB500, 0x4A02, 0x3201, 0x4710, 0xBC01, 0x4700),       # the constant, then something added to it
    (0x4A01, 0x467B, 0x469E, 0x4710),                       # mov r3, pc; mov lr, r3: a call
    (0x467B, 0x469E, 0x4A00, 0x4710),                       # the same, its address loaded last
    (0x4A02, *BL, 0x4710, 0xBC01, 0x4700),                  # a call between: r2 is what it left
    (0x4A02, 0x2800, 0xD000, 0x2200, 0x4710, NOP),          # beq over a movs r2, #0: another way in
    (0x4A00, 0x4770),                                       # bx lr
])
def test_any_other_bx_is_an_ordinary_one(halves):
    assert _bx(_code(*halves)) in ("bx R", "bx lr")


def test_the_attempt_is_the_original_beside_the_covered_instructions():
    target = _ops(0x2001, STILL, NOP, NOP, 0x2102)
    same = lambda *halves: asm_evidence.same_beside(target, _ops(*halves), {2, 3, 4})  # noqa: E731
    assert same(0x2001, 0x2102)               # nothing in their place
    assert same(0x2001, *BL, 0x2102)          # a call in their place
    assert not same(0x2001, 0x2103)           # another constant after them
    assert not same(0x2102)                   # one instruction short
    assert not same(0x2001, *[0x2200] * 12, 0x2102)  # far more than they are
    assert asm_evidence.elsewhere(target, _ops(0x2001, 0x2103), {2, 3, 4})


def test_written_assembly_is_held_against_the_covered_instructions():
    covered = asm_evidence.Covered("thumb", [("adds r3, r3, #0", "mov r8, r8", "mov r8, r8")])
    covered([("mov r3, r3", "nop", "nop")])
    covered([("mov r3, r3",), ("nop",)])
    from decompnet.inline_asm import AsmRefused
    for bad in ([("nop", "nop", "nop")], [("mov r4, r4",)], [()], [("mov r3, r3", "nop", "nop"), ("nop",)]):
        with pytest.raises(AsmRefused, match="evidence"):
            covered(bad)
    assert asm_forms.same_instruction("lw %0, 4($5)", "lw $v0, 4($a1)")
    assert not asm_forms.same_instruction("lw %0, 8($5)", "lw $v0, 4($a1)")


def test_evidence_is_for_the_code_it_was_checked_on():
    kept = {"target": asm_evidence._digest(b"abcd"), "insns": 1, "groups": []}
    row = {"meta": json.dumps({asm_evidence.KEY: kept}), "target": b"abcd"}
    assert asm_evidence.saved(row) == kept
    assert asm_evidence.saved({**row, "target": b"abcdef"}) is None  # its end moved
    assert asm_evidence.saved({**row, "meta": "{broken needs_asm\"needs_asm\""}) is None
