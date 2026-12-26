"""A leaf in $a2-$t9 that never uses $v0/$v1 is hand-written when GCC built the game, and may be C when IDO did."""

import json

import pytest

from decompnet import consoles
from decompnet.app import twins
from decompnet.app.engine import RomNetwork

JR_RA, NOP = 0x03E00008, 0
# homemade: doubles the count, then adds the pairs of a table into another
MIXER = (0x00063040,  # sll $a2, $a2, 1
         0x8C8B0000,  # lw $t3, 0($a0)
         0x8C880004,  # lw $t0, 4($a0)
         0x010B4821,  # addu $t1, $t0, $t3
         0xACA90000,  # sw $t1, 0($a1)
         0x24C6FFFF,  # addiu $a2, $a2, -1
         0x1CC0FFFA,  # bgtz $a2, the first lw
         0x24840008,  # addiu $a0, $a0, 8 (the slot)
         JR_RA, NOP)


def code(words, console):
    order = "big" if console.big_endian else "little"
    return b"".join(w.to_bytes(4, order) for w in words)


@pytest.mark.parametrize("platform", ["n64", "psx"])
def test_the_code_alone_is_only_evidence_against_gcc(platform):
    console = consoles.get(platform)
    mixer = code(MIXER, console)
    assert console.asm_reason(mixer) is None  # IDO writes this
    assert "GCC" in console.gcc_asm_reason(mixer)

    def changed(at, word):
        return console.gcc_asm_reason(code(MIXER[:at] + (word,) + MIXER[at + 1:], console))
    assert changed(3, 0x010B1021) is None  # addu $v0, $t0, $t3: GCC's first choice
    assert changed(1, 0x8C8E0000) is None  # lw $t6, 0($a0): IDO's first temporary (libultra in a GCC game)
    assert changed(5, 0x0C000400) is None  # jal: not a leaf
    assert console.gcc_asm_reason(code(MIXER[:-2], console)) is None  # a piece of a function
    assert console.gcc_asm_reason(code((0x8C880000, 0xACA80000, JR_RA, NOP), console)) is None  # too little to say


@pytest.mark.parametrize("platform", ["ps2", "psp"])
def test_not_on_consoles_that_pass_arguments_in_t_registers(platform):
    console = consoles.get(platform)
    assert console.gcc_asm_reason(code(MIXER, console)) is None


def test_other_processors_have_no_such_rule():
    assert consoles.get("gba").gcc_asm_reason(bytes(8)) is None


def game(tmp_path, monkeypatch, toolchain, matched):
    from decompnet.app import boundary_review, sdk_assembly
    monkeypatch.setattr(boundary_review, "refresh", lambda *args: None)
    monkeypatch.setattr(sdk_assembly, "discover_known", lambda *args: 0)
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    config = {"kind": "rom", "platform": "n64", "big_endian": True, "compiler": {"toolchain": toolchain, "flags": ["-O2"]}}
    target = code(MIXER, consoles.get("n64"))
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,arch,root,config) VALUES('game','game','mips',?,?)",
                         (str(tmp_path), json.dumps(config))).lastrowid
        for n in range(matched):
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,status,vram,rom_offset) VALUES(?,?,8,2,'matched',?,?)",
                       (pid, f"done{n}", 0x80002000 + n * 8, 0x2000 + n * 8))
        db.execute("INSERT INTO functions(project_id,name,size,n_insns,status,target,vram,rom_offset) "
                   "VALUES(?,'mixer',?,?,'open',?,?,?)", (pid, len(target), len(MIXER), target, 0x80001000, 0x1000))
    return net


@pytest.mark.parametrize("toolchain, matched, aside", [
    ("gcc-2.7.2-kmc", twins.GCC_KNOWN_AFTER, 1),
    ("gcc-2.7.2-kmc", twins.GCC_KNOWN_AFTER - 1, 0),  # the profile is still a guess
    ("ido-7.1", twins.GCC_KNOWN_AFTER, 0),
])
def test_the_pass_sets_it_aside_only_where_gcc_is_known(tmp_path, monkeypatch, toolchain, matched, aside):
    net = game(tmp_path, monkeypatch, toolchain, matched)
    assert net.twins.set_aside_asm(net.project_row("game")) == aside
    row = net._function("mixer", "game")
    assert row["status"] == ("asm" if aside else "open")
    assert ("GCC" in json.loads(row["meta"] or "{}").get("asm_code", "")) == bool(aside)


def test_one_function_is_set_aside_before_a_deep_search_unless_given_back(tmp_path, monkeypatch):
    net = game(tmp_path, monkeypatch, "gcc-2.7.2-kmc", twins.GCC_KNOWN_AFTER)
    project = net.project_row("game")
    assert "GCC" in net.twins.set_aside_function_asm(project, net._function("mixer", "game"))
    net.reopen("mixer", "game")
    assert net.twins.set_aside_function_asm(project, net._function("mixer", "game")) is None
    assert net.twins.set_aside_asm(project) == 0
