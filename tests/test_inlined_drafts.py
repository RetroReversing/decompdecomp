"""A matched function the compiler inlined, called in the draft of the function that holds it (arch/arm_inlined.py,
app/inlined_drafts.py). The assembly and the C are made up."""
import json

import pytest

from decompnet import toolchains
from decompnet.app import inlined_drafts
from decompnet.app.engine import RomNetwork
from decompnet.app.engine.common import BASE_HEADER
from decompnet.arch import arm_inlined

# u32 stir(u32 salt): two steps of a counter, the second stored, both mixed with the argument
STIR = """\tthumb_func_start stir
stir:
\tpush {r4, lr}
\tldr r4, _08000130 @ =0x03001000
\tldr r1, [r4]
\tldr r2, _08000134 @ =0x01000193
\tmuls r1, r2
\tadds r1, r1, r0
\tlsrs r3, r1, #0x08
\tmuls r1, r2
\tadds r1, #0x07
\tstr r1, [r4]
\tlsrs r1, r1, #0x10
\tlsls r3, r3, #0x10
\torrs r3, r1
\tadds r0, r3, #0
\tpop {r4}
\tpop {r1}
\tbx r1
_08000130: .4byte 0x03001000
_08000134: .4byte 0x01000193
"""
STIR_C = """extern u32 D_03001000;

/* the counter's next two values */
u32 stir(u32 salt) {
    u32 a = D_03001000 * 0x01000193 + salt;
    D_03001000 = a * 0x01000193 + 7;
    return ((a >> 8) << 16) | (D_03001000 >> 16);
}
"""
# void deal(u8 *out, s32 seed): out[3] = pick(stir(seed)); other registers, another order, a mask the shift drops
DEAL = """\tthumb_func_start deal
deal:
\tpush {r4, r5, r6, r7, lr}
\tadds r7, r0, #0
\tadds r6, r1, #0
\tldr r5, _08000230 @ =0x01000193
\tldr r3, _08000234 @ =0x03001000
\tldr r0, [r3]
\tmuls r0, r5
\tadds r0, r6, r0
\tadds r2, r0, #0
\tlsrs r0, r0, #0x08
\tmuls r2, r5
\tldr r4, _08000238 @ =0x0000FFFF
\tands r0, r4
\tadds r2, #0x07
\tlsls r0, r0, #0x10
\tstr r2, [r3]
\tlsrs r2, r2, #0x10
\torrs r0, r2
\tbl pick
\tstrb r0, [r7, #0x03]
\tpop {r4, r5, r6, r7}
\tpop {r0}
\tbx r0
_08000230: .4byte 0x01000193
_08000234: .4byte 0x03001000
_08000238: .4byte 0x0000FFFF
"""
DONOR = arm_inlined.Donor("stir", STIR, 1, True)


def called(asm, donor=DONOR):
    return arm_inlined.Finder().with_calls(asm, [donor])


def code(asm):
    return [line.split("@")[0].strip() for line in asm.splitlines() if line.startswith("\t")]


def test_a_copy_in_other_registers_and_another_order_is_a_call():
    asm, counts = called(DEAL)
    assert counts == {"stir": 1}
    assert code(asm)[1:] == ["push {r4, r5, r6, r7, lr}", "adds r7, r0, #0", "mov r0, r1", "bl stir", "mov r0, r0",
                             "bl pick", "strb r0, [r7, #0x03]", "pop {r4, r5, r6, r7}", "pop {r0}", "bx r0"]


def test_a_high_register_keeps_the_name_the_listing_gives_it():
    high = DEAL.replace("adds r6, r1, #0", "mov sb, r1\n\tmovs r1, #0").replace("adds r0, r6, r0", "add r0, sb")
    assert "\tmov r0, sb\n\tbl stir\n" in called(high)[0]
    assert "\tmov r0, r9\n\tbl stir\n" in called(high.replace("sb", "r9"))[0]


def test_two_copies_are_two_calls():
    first, rest = DEAL.split("\tpop {r4, r5, r6, r7}\n")
    again = first[first.index("\tldr r3, _08000234"):]
    asm, counts = called(first + again + "\tpop {r4, r5, r6, r7}\n" + rest)
    assert counts == {"stir": 2} and code(asm).count("bl stir") == 2 and "0x0000FFFF" not in "".join(code(asm))


def test_a_copy_with_a_call_in_it_is_told_by_what_the_call_is_given():
    donor = arm_inlined.Donor("open", """open:
\tpush {r4, lr}
\tadds r4, r0, #0
\tmovs r1, #0
\tstrb r1, [r4, #0x05]
\tldr r1, [r4, #0x08]
\tlsls r1, r1, #0x02
\tadds r1, r1, r4
\tldr r2, [r1, #0x10]
\tadds r0, r4, #0
\tadds r0, #0x20
\tmovs r1, #0x03
\tbl notify
\tpop {r4}
\tpop {r0}
\tbx r0
""", 1, False)
    held = """f:
\tpush {r5, lr}
\tldr r5, [r0]
\tmovs r3, #0
\tldr r2, [r5, #0x08]
\tstrb r3, [r5, #0x05]
""" + """\tpop {r5}
\tpop {r0}
\tbx r0
"""
    whole = held.replace("\tldr r2, [r5, #0x08]\n\tstrb r3, [r5, #0x05]\n", """\tstrb r3, [r5, #0x05]
\tldr r2, [r5, #0x08]
\tlsls r2, r2, #0x02
\tadds r2, r5, r2
\tldr r2, [r2, #0x10]
\tmovs r1, #0x03
\tadds r0, r5, #0
\tadds r0, #0x20
\tbl notify
""")
    asm, counts = called(whole, donor)
    assert counts == {"open": 1} and "bl notify" not in asm and "\tmov r0, r5\n\tbl open\n" in asm
    assert called(whole.replace("movs r1, #0x03", "movs r1, #0x04"), donor) == (whole.replace("movs r1, #0x03", "movs r1, #0x04"), {})
    assert called(held, donor) == (held, {})


@pytest.mark.parametrize("change", [
    ("adds r2, #0x07", "adds r2, #0x08"),                               # another number
    ("ldr r4, _08000238 @ =0x0000FFFF", "movs r4, #0xFF"),              # a mask that can be seen
    ("\tstr r2, [r3]\n", "\tldrb r1, [r7]\n\tstr r2, [r3]\n"),          # an access of the caller's own between them
    ("\tstr r2, [r3]\n", "\tstr r2, [r3, #0x04]\n"),                    # another address
    ("\tbl pick\n", "\tadds r0, r0, r2\n\tbl pick\n"),                  # a value of the copy's used after it
    ("\tstrb r0, [r7, #0x03]\n", "\tstrb r0, [r7, #0x03]\n\tbl stir\n"),  # the function is called: nobody inlined it
])
def test_anything_unsure_leaves_the_assembly_as_it_is(change):
    asm = DEAL.replace(*change)
    assert asm != DEAL and called(asm) == (asm, {})


@pytest.mark.parametrize("line", ["ldr r2, [r0, r1, lsl #2]", "ldr r5, [r0, r1, lsl #2]", "str r2, [r0, r1, lsl #2]",
                                  "ldr r2, [r0, -r1]"])
def test_an_address_that_is_no_plain_sum_is_not_read(line):
    # (a crash report: the shifted index of ARM code had no register to name, and the machine drafts stopped)
    asm = f"""\tarm_func_start pick
pick:
\tpush {{r4, r5, lr}}
\tldr r5, _08000330 @ =0x01000193
\t{line}
\tadd r0, r2, r5
\tpop {{r4, r5, lr}}
\tbx lr
_08000330: .4byte 0x01000193
"""
    assert called(asm) == (asm, {})
    items, pool = arm_inlined._read(asm)
    assert next(ins for ins in items if ins.op == line[:3] and "[" in ins.args[1]).kind == "unknown"
    held = arm_inlined._always(items, pool, arm_inlined._Values())
    assert ("r5" in held) is ("r5" not in line)


def test_only_a_straight_function_can_be_called():
    assert arm_inlined.straight(STIR)
    looped = STIR.replace("\tmuls r1, r2\n", "\tbeq _08000130\n\tmuls r1, r2\n", 1)
    assert not arm_inlined.straight(looped)
    assert called(DEAL, arm_inlined.Donor("stir", looped, 1, True)) == (DEAL, {})
    short = arm_inlined.Donor("set", "set:\n\tmovs r1, #1\n\tstr r1, [r0]\n\tbx lr\n", 1, False)
    assert not arm_inlined.Finder().source(short).usable


@pytest.mark.parametrize("head,expected", [
    ("u32 f(void)", (0, True, "s32 f(void);")),
    ("static inline void f(struct Actor *a, u8 kind)", (2, False, "void f(void *, s32);")),
    ("Actor *f(s16 xs[], unsigned int n)", (2, True, "void * f(void *, s32);")),
    ("s64 f(s32 a)", None), ("void f(Vec v)", None), ("void f(s32 a, s32 b, s32 c, s32 d, s32 e)", None)])
def test_a_signature_m2c_can_read(head, expected):
    assert inlined_drafts.signature(f"/* f(x) {{ */\n{head} {{\n}}\n", "f") == expected


@pytest.fixture
def game(tmp_path):
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    cfg = {"kind": "rom", "platform": "gba", "compiler": {"toolchain": "gcc-3.0-gba", "flags": ["-O2", "-mthumb"]}}
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,root,arch,config) VALUES(?,?,?,?,?)",
                         ("demo", "Demo", str(tmp_path), "arm", json.dumps(cfg))).lastrowid
        db.execute("INSERT INTO context_versions(project_id,version,header,created_at) VALUES(?,1,?,0)", (pid, BASE_HEADER))
        for name, vram, asm, status, source in (("stir", 0x8000100, STIR, "open", None), ("deal", 0x8000200, DEAL, "open", None)):
            db.execute("INSERT INTO functions(project_id,name,unit,vram,size,n_insns,asm,status,matched_source) VALUES(?,?,'a',?,0x40,24,?,?,?)",
                       (pid, name, vram, asm, status, source))
    return net, net._project("demo")


def row(net, name):
    return net.store.one("SELECT * FROM functions WHERE name=?", name)


def match(net, monkeypatch):
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched',matched_source=? WHERE name='stir'", (STIR_C,))
    monkeypatch.setattr(inlined_drafts, "FRESH", 0)


def test_a_draft_is_made_again_once_what_it_holds_is_matched(game, monkeypatch):
    net, proj = game
    before = net._draft_plan(row(net, "deal"), proj)[0]
    assert inlined_drafts.held(net, proj, row(net, "deal")) == []
    match(net, monkeypatch)
    assert [r["name"] for r in inlined_drafts.held(net, proj, row(net, "deal"))] == ["stir"]
    after = net._draft_plan(row(net, "deal"), proj)[0]
    assert after != before and net._draft_plan(row(net, "deal"), proj)[0] == after


@pytest.mark.skipif(toolchains.installed("m2c") is None, reason="needs m2c")
def test_the_draft_calls_the_matched_function(game, monkeypatch):
    net, proj = game
    match(net, monkeypatch)
    draft = net._seed_for(row(net, "deal"), proj)
    assert "static __inline__ u32 stir_inline(u32 salt) {" in draft and "stir is matched and inlined here" in draft
    body = draft[draft.index("deal("):]
    assert "pick(stir_inline(arg1))" in body and "0x01000193" not in body and "stir(" not in draft.replace("stir_inline(", "")


@pytest.mark.skipif(toolchains.installed("m2c") is None, reason="needs m2c")
def test_a_draft_that_cannot_call_it_is_the_ordinary_one(game, monkeypatch):
    net, proj = game
    match(net, monkeypatch)
    monkeypatch.setattr(inlined_drafts, "draft", lambda *a: None)
    draft = net._seed_for(row(net, "deal"), proj)
    assert "stir" not in draft and "pick(" in draft and "0x03001000" in draft
