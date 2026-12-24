"""The GBA SDK's functions are told by their bytes, with no SDK here: every body in these tests is homemade, and the
table is a small one made from them (the shipped one is only checked for what it may hold)."""
from __future__ import annotations

import importlib.util
import json
import re
import struct
from pathlib import Path

import pytest

from decompnet.app import sdk_assembly
from decompnet.app.engine import RomNetwork
from decompnet.app.sdk_assembly import discover_known
from decompnet.app.sdk_names import name_functions
from decompnet.app.source_assembly import verified
from decompnet.consoles.gba import GBA, sdk_library
from decompnet.consoles.gba.split import GbaFunction
from decompnet.rom import Picked
from decompnet.rom.split import Segment, SplitResult

ROOT = Path(__file__).resolve().parent.parent
BASE = 0x08000000


def _tool():
    spec = importlib.util.spec_from_file_location("gba_sdk_signatures", ROOT / "tools" / "gba_sdk_signatures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _tool()

# --- homemade library code: Thumb that means nothing, long enough to be told from anything else
STUB = bytes.fromhex("63df7047")  # swi 0x63; bx lr (no such BIOS call)
FILL = b"".join((0x3001 + n % 7 * 0x100).to_bytes(2, "little") for n in range(18))  # adds rN, #1 ...


def _bl(at: int, dest: int) -> bytes:
    code = bytearray(4)
    sdk_library.write_branch(code, 0, sdk_library.THUMB, dest - at)
    return bytes(code)


def _caller(at: int = 0, call: int = 4, address: int = 0) -> bytes:
    """push {lr}; ldr r0, [pc, #40]; bl; ...; pop {r1}; bx r1; .word address, address + 8"""
    code = bytes.fromhex("00b5") + b"\x0a\x48" + _bl(at + 4, call) + FILL + bytes.fromhex("02bc0847")
    assert len(code) == 48
    return code + struct.pack("<2I", address & 0xFFFFFFFF, address + 8 & 0xFFFFFFFF)


def _object(functions, relocations=(), undefined=()) -> bytes:
    """An ARM object: `functions` (name, code, size to declare), `relocations` (offset, type, symbol name)."""
    text = b"".join(code for _, code, _ in functions)
    names = b"\0"
    symbols = [bytes(16)]
    index = {}

    def symbol(name, value, size, kind, section):
        nonlocal names
        index[name] = len(symbols)
        symbols.append(struct.pack("<IIIBBH", len(names), value, size, 0x10 | kind, 0, section))
        names += name.encode() + b"\0"

    at = 0
    for name, code, size in functions:
        symbol(name, at, size, 13, 1)  # 13: the period tools' Thumb function
        at += len(code)
    for name in undefined:
        symbol(name, 0, 0, 0, 0)
    rel = b"".join(struct.pack("<II", offset, index[name] << 8 | kind) for offset, kind, name in relocations)
    shstr = b"\0.text\0.rel.text\0.symtab\0.strtab\0.shstrtab\0"
    parts = [(1, 1, 6, text, 0, 0, 0), (7, 9, 0, rel, 3, 1, 8), (17, 2, 0, b"".join(symbols), 4, 1, 16),
             (25, 3, 0, names, 0, 0, 0), (33, 3, 0, shstr, 0, 0, 0)]
    out, headers = bytearray(52), [bytes(40)]
    for name, kind, flags, data, link, info, entry in parts:
        headers.append(struct.pack("<10I", name, kind, flags, 0, len(out), len(data), link, info, 4, entry))
        out += data + bytes(-len(data) % 4)
    out[:52] = struct.pack("<16sHHIIIIIHHHHHH", b"\x7fELF\x01\x01\x01", 1, 40, 1, 0, 0, len(out), 0, 52, 0, 0, 40, 6, 5)
    return bytes(out) + b"".join(headers)


def _library() -> bytes:
    """Homemade "libtoy": a BIOS stub in assembly (no size), and C that calls out and loads two addresses of one symbol."""
    unlinked = _caller(call=4)  # the assembler leaves `bl` to itself, and the words hold only their addends
    return _object([("ToyCall", STUB, 0), ("ToyRead", unlinked, len(unlinked))],
                   [(4 + 4, 10, "ToyWait"), (4 + 48, 2, "toy_state"), (4 + 52, 2, "toy_state")], ["ToyWait", "toy_state"])


@pytest.fixture
def toy(monkeypatch):
    lines = [tool._line(entry, {"libtoy"}) for entry, _, _ in tool.entries(_library())]
    table = sdk_library.parse(lines)
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    monkeypatch.setattr(type(GBA), "sdk_assembly_sizes", sdk_library.sizes())
    monkeypatch.setattr(type(GBA), "support_sizes", sdk_library.sizes())
    return lines


def test_the_tool_clears_exactly_what_the_linker_writes(toy):
    stub, read = (line.split("\t") for line in toy)
    assert stub[1:5] == ["4", "ToyCall", "asm", "-"]
    assert read[1:5] == ["56", "ToyRead", "c", "4:t:0:0,48:a:1:0,52:a:1:8"]


def test_a_linked_function_is_told_wherever_it_and_its_symbols_went(toy):
    for at, call, address in ((0x100, 0x4000, 0x03000040), (0x8000, 0x20, 0x02030000)):
        body = _caller(at, call, address)
        found = GBA.sdk_assembly_identity(body)
        assert found["name"] == "ToyRead" and found["from_c"] and "3 fields" in found["evidence"]
    stub = GBA.sdk_assembly_identity(STUB)
    assert stub["name"] == "ToyCall" and "from_c" not in stub  # an exact hand-written body: SDK assembly
    assert GBA.support_identity(STUB) == "ToyCall"


def test_what_a_linker_would_not_have_left_there_is_no_identity(toy):
    body = _caller(0x100, 0x4000, 0x03000040)
    identify = sdk_library.identify
    assert identify(body)
    assert identify(body[:4] + b"\0\0\0\0" + body[8:]) is None  # no call where the library has one
    assert identify(_caller(0x100, 0x4000, 0x00000040)) is None  # the word holds no address
    assert identify(body[:52] + struct.pack("<I", 0x0300004C)) is None  # two places for one symbol
    assert identify(body[:10] + b"\x02" + body[11:]) is None  # another instruction
    assert identify(body[:-4]) is None and identify(body + body[:2]) is None  # not the whole body, or more
    assert GBA.sdk_assembly_identity(body, big_endian=True) is None


def test_alignment_after_a_body_is_not_part_of_it(monkeypatch):
    stub = STUB[:2] + bytes.fromhex("0130") + STUB[2:]  # 6 bytes: the assembler fills up the word
    entries = [entry for entry, _, _ in tool.entries(_object([("ToyPad", stub + b"\0\0", 0)]))]
    assert [e[1] for e in entries] == [6]
    table = sdk_library.parse([tool._line(entries[0], {"libtoy"})])
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    for pad in (b"", b"\0\0", b"\xc0\x46"):
        assert sdk_library.identify(stub + pad)["name"] == "ToyPad"
    assert sdk_library.identify(stub + b"\x01\x30") is None


def test_functions_that_differ_only_in_what_they_call_are_left_out():
    """m4aSongNumStop and m4aSongNumContinue: with the call cleared, one was taken for the other."""
    body = _caller()
    data = _object([("ToyStop", body, len(body)), ("ToyGoOn", body, len(body)), ("ToyCall", STUB, 0)],
                   [(4, 10, "a"), (len(body) + 4, 10, "b")], ["a", "b"])
    rows = {entry: (shape, {"libtoy"}) for entry, shape, _ in tool.entries(data)}
    assert {entry[2] for entry in tool._apart(rows)} == {"ToyCall"}


def test_a_call_within_the_library_is_cleared_in_c_and_kept_in_assembly():
    """Another release of the library moves its functions apart; the assembler leaves no relocation for such a call."""
    callee = FILL + bytes.fromhex("7047") + FILL[:2]
    code = _caller(at=len(callee), call=0)
    for size, fields in ((len(code), ((4, "t", 0, 0),)), (0, ())):
        found = {entry[2]: entry for entry, _, _ in tool.entries(_object([("Callee", callee, len(callee)),
                                                                          ("Caller", code, size)]))}
        assert found["Caller"][4] == fields


def test_a_bodys_two_names_are_no_identity(monkeypatch):
    lines = [tool._line(entry, {"libtoy"}) for entry, _, _ in tool.entries(_library())]
    exact = _caller(0x100, 0x4000, 0x03000040)
    entry = next(e for e, _, _ in tool.entries(_object([("ToyOther", exact, len(exact))])))
    whole = (tool.hashlib.sha256(exact).hexdigest(), *entry[1:4], ())
    table = sdk_library.parse([*lines, tool._line(whole, {"libtoy"})])
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    assert sdk_library.identify(exact) is None
    assert sdk_library.identify(_caller(0x104, 0x4000, 0x03000040))["name"] == "ToyRead"


def test_call_thunks_are_the_compilers_runtime():
    assert sdk_library.identify(b"\x18\x47\xc0\x46")["name"] == "_call_via_r3"
    assert sdk_library.identify(b"\x68\x47")["name"] == "_call_via_sp"
    assert sdk_library.identify(b"\x70\x47") is None  # `bx lr`: an empty C function too


def test_the_shipped_table_holds_hashes_and_names_only():
    lines = sdk_library.TABLE.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# AGB SDK 3.0") and "no code" in lines[0]
    names = set()
    for line in lines[2:]:
        digest, size, name, made, fields, libraries = line.split("\t")
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and re.fullmatch(r"\w+", name) and made in ("c", "asm") and libraries
        assert fields == "-" or re.fullmatch(r"(\d+:[atb]:\d+:-?\d+,)*\d+:[atb]:\d+:-?\d+", fields)
        cleared = 0 if fields == "-" else 4 * len(fields.split(","))
        assert int(size) - cleared >= 32 or fields == "-", name  # enough left to tell a function by
        names.add(name)
    assert {"CpuFastSet", "SoftResetRom", "ReadEepromDword", "IdentifyFlash", "SoundMainRAM", "__muldi3"} <= names


# --- in a project

READ, CALL, OWN = BASE + 0x100, BASE + 0x138, BASE + 0x13C


def _game(tmp_path, monkeypatch):
    net = RomNetwork(tmp_path / "db", tmp_path)
    read, own = _caller(0x100, 0x13C, 0x03000040), bytes.fromhex("0120") + FILL + bytes.fromhex("7047")
    rom = bytes(0x100) + read + STUB + own
    rom += bytes(-len(rom) % 4)

    def functions():
        refs = [(4, 10, OWN), (48, 2, 0x03000040), (52, 2, 0x03000048)]
        return [GbaFunction(f"sub_{at:08X}", at, at - BASE, code, f"\tthumb_func_start sub_{at:08X}\n", len(code) // 2, True, r)
                for at, code, r in ((READ, read, refs), (CALL, STUB, []), (OWN, own, []))]

    monkeypatch.setattr(type(GBA), "split_game", lambda self, workdir, *a, **k: SplitResult(
        functions(), [], [Segment("rom", 0, len(rom), BASE)], {}, workdir / "f.cfg", "", "", "gba", 0, "rom.gba"))
    picked = Picked("gba", rom, "rom.gba", {"title": "Toy", "size": len(rom), "game_code": "ATGE", "region": "US",
                                            "compiler_guess": "AGBCC", "sha1": "toy"}, False)
    slug = net.import_split(GBA, picked, toolchain="agbcc", flags=["-O2", "-mthumb-interwork"], log=lambda *_: None)
    return net, slug


def _rows(net, slug):
    return {r["vram"]: r for r in net.project_store(slug).all("SELECT * FROM functions")}


def test_import_names_and_sets_aside_the_sdks_functions(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    rows, proj = _rows(net, slug), net.project_row(slug)
    assert [(rows[at]["name"], rows[at]["status"]) for at in (READ, CALL, OWN)] == [
        ("ToyRead", "asm"), ("ToyCall", "asm"), (f"sub_{OWN:08X}", "open")]
    assert all(verified(proj, rows[at]) for at in (READ, CALL))
    proofs = [json.loads(rows[at]["meta"])["verified_assembly"] for at in (READ, CALL)]
    assert [(p["kind"], bool(p.get("from_c"))) for p in proofs] == [("sdk", True), ("sdk", False)]
    assert net.symbols(proj["id"]).resolve("ToyRead") == READ


def _forget(net, slug, **values):
    """The project as an app without the table imported it: open functions named by their address."""
    with net.project_store(slug).tx() as db:
        db.execute("UPDATE functions SET status='open', meta=json_object('thumb', json('true'))")
        db.execute("UPDATE functions SET name=printf('sub_%08X', vram)")
        for column, value in values.items():
            db.execute(f"UPDATE functions SET {column}=? WHERE vram=?", (value, READ))


def test_check_again_finds_them_in_an_older_project(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    _forget(net, slug)
    name_functions(net, slug)
    rows = _rows(net, slug)
    assert [rows[at]["status"] for at in (READ, CALL, OWN)] == ["asm", "asm", "open"]
    detail = net.function_detail(slug, rows[READ]["name"], include_hints=False)
    assert detail["display_name"] == "ToyRead"
    assert net.symbols(net.project_row(slug)["id"]).resolve("ToyRead") == READ  # what a candidate calls it


def test_a_match_keeps_its_source_and_gains_the_name(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    source = "int readSomething(void) { return 1; }\n"
    _forget(net, slug, name="readSomething", status="matched", matched_source=source)
    name_functions(net, slug)
    row = _rows(net, slug)[READ]
    assert (row["name"], row["status"], row["matched_source"]) == ("readSomething", "matched", source)
    assert net.sdk_functions(net.project_row(slug))[row["id"]]["names"] == ["ToyRead"]
    with net.project_store(slug).tx() as db:  # another body there (a split, a join): the note goes
        db.execute("UPDATE functions SET target=? WHERE id=?", (FILL, row["id"]))
    sdk_library.record(net, net.project_row(slug))
    assert "sdk_identity" not in json.loads(_rows(net, slug)[READ]["meta"])


def test_the_library_setting_and_a_reopening_are_respected(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    assert sdk_assembly.choose_c(net, slug, False) == 1
    assert discover_known(net, net.project_row(slug)) == 0
    rows = _rows(net, slug)
    assert (rows[READ]["status"], rows[CALL]["status"]) == ("open", "asm")  # hand-written: no C to go back to
    sdk_assembly.choose_c(net, slug, True)
    with net.project_store(slug).tx() as db:
        db.execute("UPDATE functions SET meta=json_set(COALESCE(meta, '{}'), '$.reopened', json('true')) WHERE vram=?", (READ,))
    assert discover_known(net, net.project_row(slug)) == 0
    assert _rows(net, slug)[READ]["status"] == "open"
