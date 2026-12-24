"""Joining functions keeps a listing with every instruction, and boundary evidence reads ARM and Thumb code.

Homemade code only: a few hand-assembled Thumb, ARM and PowerPC functions."""
import json
import struct

import pytest

from decompnet import consoles
from decompnet.app import boundary_evidence, boundary_investigations, listings, tools
from decompnet.app.engine import RomNetwork
from decompnet.arch import arm_flow
from decompnet.network import NetworkError

BASE = 0x08000000
# push {r4,lr}; ldr r4,[pc,#20]; ldr r0,[r4]; cmp r0,#0; beq 0x0E; bl 0x1C; movs r0,#1 ...
HEAD = struct.pack("<8H", 0xB510, 0x4C05, 0x6820, 0x2800, 0xD001, 0xF000, 0xF807, 0x2001)
# ... pop {r4}; pop {r1}; bx r1; (filler); .word 0x03000040 | then bx lr; filler: a function of its own
TAIL = struct.pack("<4HI", 0xBC10, 0xBC02, 0x4708, 0, 0x03000040)
OTHER = struct.pack("<2H", 0x4770, 0)
CUT = len(HEAD)


def project(tmp_path, functions, platform="gba", base=BASE, meta=None, big=False, listing=None):
    """A project of `functions` [(name, code)], one after the other."""
    console = consoles.get(platform)
    net = RomNetwork(tmp_path / "test.db", tmp_path)
    image = b"".join(code for _, code in functions)
    (tmp_path / "game.bin").write_bytes(image)
    config = {"kind": "rom", "platform": platform, "big_endian": big, "compiler": {"toolchain": "agbcc", "flags": ["-O2"]},
              "rom": {"file": "game.bin", "sha1": "toy"},
              "segments": [{"name": "main", "rom_start": 0, "rom_end": len(image), "vram": base}]}
    with net.store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,root,arch,big_endian,config) VALUES(1,'toy','toy',?,?,?,?)",
                   (str(tmp_path), console.arch, int(big), json.dumps(config)))
        at = 0
        for name, code in functions:
            row = {"name": name, "target": code, "vram": base + at, "rom_offset": at, "unit": "main", "relocs": "[]",
                   "meta": json.dumps(meta or {})}
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,relocs,asm,status,unit,vram,rom_offset,meta)"
                       " VALUES(1,?,?,?,?,'[]',?,'open','main',?,?,?)",
                       (name, len(code), len(code) // console.instruction_size(row), code,
                        listing(row) if listing else console.listing(row), base + at, at, row["meta"]))
            db.execute("INSERT INTO symbols(project_id,name,address,size,kind) VALUES(1,?,?,?,'func')",
                       (name, base + at, len(code)))
            at += len(code)
    return net


def thumb(tmp_path):
    return project(tmp_path, [("head", HEAD), ("tail", TAIL), ("other", OTHER)], meta={"thumb": True})


def instructions(asm):
    return [line.strip() for line in asm.splitlines() if line.startswith("\t") and "func_start" not in line]


def test_a_joined_thumb_function_keeps_its_listing_and_counts_thumb_instructions(tmp_path):
    net = thumb(tmp_path)
    net.join_rom_functions("toy", ["head", "tail"], "one function")
    row = net._function("head", "toy")
    assert row["target"] == HEAD + TAIL
    assert row["n_insns"] == len(HEAD + TAIL) // 2  # as the import counts Thumb code, not a MIPS word each
    lines = instructions(row["asm"])
    assert lines[:3] == ["push {r4, lr}", "ldr r4, _08000018 @ =0x03000040", "ldr r0, [r4]"]
    assert "pop {r1}" in lines and "bx r1" in lines
    assert "beq _0800000E" in lines and "_0800000E:" in row["asm"]
    assert "_08000018: .4byte 0x03000040" in row["asm"]
    # search_rom reads it: each instruction at its own address, the pool word counted but not one
    read = dict(consoles.get("gba").listing_instructions(row))
    assert read[BASE + 14] == "movs r0, #1" and read[BASE + 20] == "bx r1" and BASE + 24 not in read
    assert row["asm"].count("func_start") == 1  # one function, so a decompiler reads one


def test_a_joined_arm_function_keeps_its_mode_and_listing(tmp_path):
    code = struct.pack("<4I", 0xE92D4010, 0xE1A04000, 0xE8BD4010, 0xE12FFF1E)
    net = project(tmp_path, [("head", code[:8]), ("tail", code[8:])], meta={"thumb": False})
    net.join_rom_functions("toy", ["head", "tail"], "one function")
    row = net._function("head", "toy")
    assert row["n_insns"] == 4 and "\tarm_func_start head" in row["asm"]
    assert instructions(row["asm"]) == ["push {r4, lr}", "mov r4, r0", "pop {r4, lr}", "bx lr"]


def test_a_joined_ps3_function_keeps_its_listing_and_every_pieces_toc_slots(tmp_path):
    code = struct.pack(">4I", 0x80620008, 0x38630001, 0x80820010, 0x4E800020)  # lwz r3,8(r2) ... lwz r4,16(r2); blr
    net = project(tmp_path, [("head", code[:8]), ("tail", code[8:])], "ps3", 0x10000, {"ptr": 4, "toc": 0x20000}, True)
    with net.store.tx() as db:
        for name, slot in (("head", 0x20008), ("tail", 0x20010)):
            db.execute("UPDATE functions SET relocs=?, meta=? WHERE name=?", (json.dumps([[2, 63, 0x30000]]),
                       json.dumps({"ptr": 4, "toc": 0x20000, "slots": {"2": slot}}), name))
    net.join_rom_functions("toy", ["head", "tail"], "one function")
    row = net._function("head", "toy")
    assert row["n_insns"] == 4 and row["asm"].count("*/") == 4 and "blr" in row["asm"]
    assert json.loads(row["meta"])["slots"] == {"2": 0x20008, "10": 0x20010}
    assert [at for at, _ in consoles.get("ps3").listing_instructions(row)] == [0x10000, 0x10004, 0x10008, 0x1000C]
    assert consoles.get("ps3").parse_function("head", row["asm"], "main").code == code


def test_a_joined_mips_function_keeps_the_pieces_own_rows(tmp_path):
    code = struct.pack(">4I", 0x24020001, 0x24420001, 0x03E00008, 0)
    net = project(tmp_path, [("head", code[:8]), ("tail", code[8:])], "n64", 0x80001000, big=True,
                  listing=lambda row: consoles.get("n64").listing(row).replace("$v0, 0x1", "$v0, %lo(kept)"))
    net.join_rom_functions("toy", ["head", "tail"], "one function")
    row = net._function("head", "toy")
    assert row["n_insns"] == 4 and row["asm"].count("*/") == 4 and "jr" in row["asm"]


def test_listings_an_older_join_emptied_are_written_again(tmp_path):
    net = thumb(tmp_path)
    net.join_rom_functions("toy", ["head", "tail"], "one function")
    want = net._function("head", "toy")
    with net.store.tx() as db:  # what the join stored before
        db.execute("UPDATE functions SET asm='\nendlabel head\n', n_insns=size/4, status='matched', matched_source='x' "
                   "WHERE name='head'")
        db.execute("UPDATE functions SET asm='\tthumb_func_start other\n@ split from thumb_func_start head\n' WHERE name='other'")
    proj = net.project_row("toy")
    assert listings.restore(net, proj) == 2
    row = net._function("head", "toy")
    assert (row["asm"], row["n_insns"]) == (want["asm"], want["n_insns"])
    assert (row["status"], row["matched_source"], row["target"]) == ("matched", "x", want["target"])
    assert instructions(net._function("other", "toy")["asm"])[0] == "bx lr"
    assert listings.restore(net, proj) == 0


def test_check_again_restores_emptied_listings(tmp_path):
    net = thumb(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET asm='\nendlabel head\n' WHERE name='head'")
    assert "1 assembly listing emptied by a boundary change written again" in net.recheck("toy")
    assert "push {r4, lr}" in net._function("head", "toy")["asm"]


def test_a_cut_luvdis_has_no_line_for_lists_both_sides(tmp_path):
    row = {"name": "f", "vram": BASE, "rom_offset": 0, "target": HEAD + TAIL + OTHER, "relocs": "[]", "n_insns": 16,
           "asm": "\tthumb_func_start f\n", "meta": '{"thumb": true}', "unit": "main"}
    head, tail = consoles.get("gba").split_function(row, BASE + len(HEAD + TAIL), "g")
    assert instructions(tail.asm)[0] == "bx lr" and "push {r4, lr}" in head.asm


def switch():
    """agbcc's switch: the table and its cases follow a jump through a register."""
    code = struct.pack("<8H", 0x0080, 0x4902, 0x1840, 0x6800, 0x4687, 0x0000, 0, 0)[:12]
    table = BASE + 16
    code += struct.pack("<I", table) + struct.pack("<2I", BASE + 24, BASE + 28)
    return code + struct.pack("<4H", 0x2001, 0x4770, 0x2002, 0x4770)


def test_a_switchs_table_and_cases_are_listed(tmp_path):
    asm = consoles.get("gba").listing({"name": "f", "vram": BASE, "target": switch(), "meta": '{"thumb": true}'})
    assert "_0800000C: .4byte _08000010" in asm
    assert "_08000010:\n\t.4byte _08000018\n\t.4byte _0800001C\n_08000018:\n\tmovs r0, #1\n\tbx lr\n_0800001C:" in asm
    broken = bytearray(switch())
    broken[16:20] = b"\xff" * 4  # not a table: the bytes stay bytes
    flow = arm_flow.read(bytes(broken), BASE, True)
    assert flow.unresolved and BASE + 24 not in flow.reached


def test_thumb_boundary_evidence_shows_both_sides_of_a_wrong_cut(tmp_path):
    net = thumb(tmp_path)
    packet = json.loads(tools._invoke(net, net.local_agent("helper")[0], "toy", "get_boundary_evidence", {"function": "head"}))
    texts = " ".join(e["text"] for e in packet["evidence"])
    assert "runs on past the current end" in packet["diagnosis"]
    assert "literal word at 0x08000018, past the current end" in texts
    lines = {line["address"]: line for line in packet["assembly"]}
    assert lines[BASE]["instruction"] == "push {r4, lr}" and lines[BASE]["inside"]
    assert lines[BASE + 10]["size"] == 4 and lines[BASE + 10]["call"]
    assert lines[BASE + CUT]["instruction"] == "pop {r4}" and not lines[BASE + CUT]["inside"]
    assert [n["name"] for n in packet["neighbours"]] == ["tail"]
    assert {"from": BASE + 10, "to": BASE + 28, "function": "head", "kind": "call",
            "instruction": lines[BASE + 10]["instruction"]} in packet["edges"]


def test_thumb_boundary_evidence_finds_a_function_merged_onto_the_end(tmp_path):
    code = HEAD + TAIL
    net = project(tmp_path, [("both", code + OTHER)], meta={"thumb": True})
    packet = boundary_evidence.read(net, "toy", "both")
    assert packet["evidence"][0]["address"] == BASE + len(code)
    assert "another function may start here" in packet["diagnosis"]
    (tmp_path / "whole").mkdir()
    whole = project(tmp_path / "whole", [("one", code)], meta={"thumb": True})
    assert "No incomplete-end warning" in boundary_evidence.read(whole, "toy", "one")["diagnosis"]


def test_arm_boundary_evidence_reads_the_functions_own_mode(tmp_path):
    code = struct.pack("<2I", 0xE0800001, 0xE12FFF1E)
    net = project(tmp_path, [("leaf", code)], meta={"thumb": False})
    lines = boundary_evidence.read(net, "toy", "leaf")["assembly"]
    assert [line["instruction"] for line in lines] == ["add r0, r0, r1", "bx lr"] and lines[1]["return"]


def test_a_processor_without_a_reader_is_refused_and_repairs_stay_mips(tmp_path):
    net = project(tmp_path, [("f", struct.pack(">I", 0x4E800020))], "ps3", 0x10000, {"ptr": 4}, True)
    with pytest.raises(NetworkError, match="needs a boundary evidence reader"):
        boundary_evidence.read(net, "toy", "f")
    (tmp_path / "gba").mkdir()
    net = thumb(tmp_path / "gba")
    with pytest.raises(NetworkError, match="MIPS"):
        boundary_investigations.configure(net, "toy", {"task": "boundary", "boundary_function": "head"}, 1)
