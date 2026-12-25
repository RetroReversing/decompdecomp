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
from decompnet.app.function_names import chosen_by_user, record
from decompnet.app.sdk_assembly import discover_known
from decompnet.app.sdk_names import name_functions
from decompnet.app.source_assembly import verified
from decompnet.consoles.gba import GBA, libgcc, sdk_library
from decompnet.consoles.gba.split import GbaFunction, thunk_calls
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


def test_the_high_register_thunks_are_called_as_agbcc_calls_them():
    assert [sdk_library.identify(bytes((0x40 | n << 3, 0x47)))["name"] for n in (9, 10, 11, 12)] == [
        "_call_via_r9", "_call_via_sl", "_call_via_fp", "_call_via_ip"]
    name_at = lambda address: ("_call_via_sl", 0) if address == 0x08000100 else ("other", 0)
    assert thunk_calls("\tbl sub_08000100", name_at) == "\tbl _call_via_r10"  # m2c's spelling


# --- told by their place

TINY = bytes.fromhex("704700bf")  # an empty function: bx lr
WAIT = bytes.fromhex("0220013800d17047")  # 8 bytes: too short to tell from a game's own


def _timer_library(first: str, *, callee: str = "ToyRead") -> bytes:
    """Three functions of one object: one long enough to tell, two that aren't."""
    body = _caller(call=4)
    return _object([(callee, body, len(body)), (first + "Wait", WAIT, len(WAIT)), (first + "Done", TINY[:2], 2)],
                   [(4, 10, "other"), (48, 2, "state"), (52, 2, "state")], ["other", "state"])


def _placed_table(monkeypatch, *libraries):
    lines = []
    for library in libraries:
        lines += [tool._line(entry, {"libtoy"}) for entry, _, _ in tool.entries(library)]
        lines.append(tool._object_line(tool.whole(library, {"ToyRead", "ToyOther"}), {"libtoy"}))
    table, objects = sdk_library.parse(lines), sdk_library.parse_objects(lines)
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    monkeypatch.setattr(sdk_library, "_objects", lambda: objects)
    monkeypatch.setattr(type(GBA), "sdk_assembly_sizes", sdk_library.sizes())
    monkeypatch.setattr(type(GBA), "support_sizes", sdk_library.sizes())


def _place(image: bytes, *spans):
    rows = [(n, BASE + at, image[at:at + size]) for n, (at, size) in enumerate(spans)]
    found = sdk_library.placed(rows, lambda at, n: image[at - BASE:at - BASE + n] if at >= BASE else None)
    return {n: (hit["name"], bool(hit.get("from_c"))) for n, hit in found.items()}


def test_neighbours_of_a_whole_library_object_are_told_by_their_place(monkeypatch):
    _placed_table(monkeypatch, _timer_library("Toy"))
    read = _caller(0x40, 0x4000, 0x03000040)
    image = bytes(0x40) + read + WAIT + TINY + TINY
    spans = (0x40, 56), (0x78, 8), (0x80, 2), (0x84, 2)
    assert _place(image, *spans) == {1: ("ToyWait", True), 2: ("ToyDone", True)}  # not the empty one after them
    assert _place(image, *spans[1:]) == {}  # nothing proves the object is here
    assert _place(image, spans[0], (0x78, 10), spans[2]) == {2: ("ToyDone", True)}  # cut elsewhere: not that function
    for changed in (0x7A, 0x80):  # one byte of the object differs: another object
        other = bytearray(image)
        other[changed] ^= 1
        assert _place(bytes(other), *spans) == {}


def test_two_objects_that_would_name_one_function_differently_name_none(monkeypatch):
    _placed_table(monkeypatch, _timer_library("Toy"), _timer_library("Flash"))
    image = bytes(0x40) + _caller(0x40, 0x4000, 0x03000040) + WAIT + TINY
    assert _place(image, (0x40, 56), (0x78, 8), (0x80, 2)) == {}


def _assembly_table(monkeypatch, run: bytes, members, alone):
    """A table with one run of hand-written routines, `members` (name, offset, size), those in `alone` also by their own
    bytes."""
    def digest(code):
        return tool.hashlib.sha256(code).hexdigest()
    lines = [f"{digest(run[at:at + size])}\t{size}\t{name}\tasm\t-\tlibtoy" for name, at, size in members if name in alone]
    lines.append(f"object\t{digest(run)}\t{len(run)}\t-\t" + ",".join(f"{n}:{a}:{z}:asm" for n, a, z in members) + "\tlibtoy")
    table, objects = sdk_library.parse(lines), sdk_library.parse_objects(lines)
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    monkeypatch.setattr(sdk_library, "_objects", lambda: objects)
    sdk_library._assembly.cache_clear()


def test_hand_written_routines_are_as_long_as_the_library_says(monkeypatch):
    long, short = FILL + bytes.fromhex("7047"), bytes.fromhex("1a68") + bytes.fromhex("7047")  # ldr r2, [r3]; bx lr
    members = ("ToyFine", 0, 38), ("ToyRead", 40, 4), ("ToyCheck", 44, 38)
    run = long + bytes(2) + short + FILL[::-1] + bytes.fromhex("7047")
    _assembly_table(monkeypatch, run, members, {"ToyFine"})
    try:
        image = bytes(0x40) + run + bytes(0x40)
        at = BASE + 0x40
        # the short one cut after its first instruction, the long one too early
        listed = [(at, 20), (at + 40, 2), (at + 44, 38)]
        assert sdk_library.extents(image, listed, BASE) == {at: 38, at + 40: 4, at + 44: 38}
        other = bytearray(image)
        other[0x40 + 41] ^= 1  # another game's own code between them
        assert sdk_library.extents(bytes(other), listed, BASE) == {at: 38}
    finally:
        sdk_library._assembly.cache_clear()


def test_the_music_players_short_routines_are_told_by_their_run():
    lines = sdk_library.MUSIC_TABLE.read_text(encoding="utf-8").splitlines()
    assert "no code" in lines[0]
    objects = sdk_library.parse_objects(lines)
    assert all(re.fullmatch(r"[0-9a-f]{64}", whole.digest) for whole in objects) and len(objects) == 2
    known = {hit[0] for shapes in sdk_library.parse(sdk_library.TABLE.read_text(encoding="utf-8").splitlines()).values()
             for digests in shapes.values() for hit in digests.values()}
    for whole in objects:
        names = {name for name, *_ in whole.members}
        assert names & known and names - known  # one that proves the run is here, and some only the run can name
        ends = [at + size for _, at, size, _ in whole.members]
        assert ends[-1] == whole.size
        assert all(end <= at for end, (_, at, *_) in zip(ends, whole.members[1:], strict=False))
    assert {"ply_prio", "ply_lfodl", "ldrb_r3_r2", "chk_adr_r2"} <= {n for whole in objects for n, *_ in whole.members}


def _division(at: int, zero: int) -> bytes:
    return FILL + _bl(at + len(FILL), zero) + bytes.fromhex("7047")


def test_what_every_division_calls_is_div0(monkeypatch):
    monkeypatch.setattr(sdk_library, "_objects", lambda: ())
    call = len(FILL)
    digest = tool.hashlib.sha256(FILL + bytes(4) + bytes.fromhex("7047")).hexdigest()
    monkeypatch.setattr(libgcc, "_ROUTINES", (("__divsi3", call + 6, call, digest),))
    monkeypatch.setattr(sdk_library, "sizes", lambda: (call + 6,))
    size, second = call + 6, 0x80
    one = _division(0, 0x40)

    def image(zero, body=b"\xf7\x46\0\0"):
        out = bytearray(0x100)
        out[:size], out[0x40:0x44], out[second:second + size] = one, body, _division(second, zero)
        return bytes(out)

    spans = (0, size), (second, size), (0x40, 4), (0x60, 2)
    assert _place(image(0x40), *spans) == {2: ("__div0", False)}
    assert _place(image(0x60), *spans) == {}  # they call two places
    assert _place(image(0x40, WAIT[:4]), *spans) == {}  # a game's own handler isn't libgcc's


def test_the_shipped_table_holds_hashes_and_names_only():
    lines = sdk_library.TABLE.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# AGB SDK 3.0") and "no code" in lines[0]
    names = set()
    for line in lines[2:]:
        if line.startswith(("#", sdk_library.OBJECT)):
            continue
        digest, size, name, made, fields, libraries = line.split("\t")
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and re.fullmatch(r"\w+", name) and made in ("c", "asm") and libraries
        assert fields == "-" or re.fullmatch(r"(\d+:[atb]:\d+:-?\d+,)*\d+:[atb]:\d+:-?\d+", fields)
        cleared = 0 if fields == "-" else 4 * len(fields.split(","))
        assert int(size) - cleared >= 32 or fields == "-", name  # enough left to tell a function by
        names.add(name)
    assert {"CpuFastSet", "SoftResetRom", "ReadEepromDword", "IdentifyFlash", "SoundMainRAM", "__muldi3",
            "__udivdi3", "memset", "strlen", "intr_main"} <= names
    # an agbcc game's Flash library has the same body under another name: only its place tells it
    assert "VerifySram_Core" not in names


def test_the_shipped_objects_hold_what_their_functions_cannot_tell():
    lines = sdk_library.TABLE.read_text(encoding="utf-8").splitlines()
    objects = sdk_library.parse_objects(lines)
    members = {name for whole in objects for name, *_ in whole.members}
    assert {"SetEepromTimerIntr", "SetFlashTimerIntr", "EepromTimerIntr", "_call_via_lr", "VerifySram_Core"} <= members
    for whole in objects:
        assert whole.size - 4 * len(whole.fields) >= 48 and len(whole.members) > 1
        ends = [at + size for _, at, size, _ in whole.members]
        assert ends[-1] == whole.size and all(end <= at for end, (_, at, _, _) in zip(ends, whole.members[1:], strict=False))


# --- in a project

READ, CALL, OWN = BASE + 0x100, BASE + 0x138, BASE + 0x13C


def _game(tmp_path, monkeypatch, after=(STUB,)):
    """ToyRead, the functions `after` it, and the game's own, which ToyRead calls."""
    net = RomNetwork(tmp_path / "db", tmp_path)
    own_at = CALL + sum(map(len, after))
    read, own = _caller(0x100, own_at - BASE, 0x03000040), bytes.fromhex("0120") + FILL + bytes.fromhex("7047")
    rom = bytes(0x100) + read + b"".join(after) + own
    rom += bytes(-len(rom) % 4)
    bodies, at = [(READ, read, [(4, 10, own_at), (48, 2, 0x03000040), (52, 2, 0x03000048)])], CALL
    for body in (*after, own):
        bodies.append((at, body, []))
        at += len(body)

    def functions():
        return [GbaFunction(f"sub_{at:08X}", at, at - BASE, code, f"\tthumb_func_start sub_{at:08X}\n", len(code) // 2, True, r)
                for at, code, r in bodies]

    monkeypatch.setattr(type(GBA), "split_game", lambda self, workdir, *a, **k: SplitResult(
        functions(), [], [Segment("rom", 0, len(rom), BASE)], {}, workdir / "f.cfg", "", "", "gba", 0, "rom.gba"))
    picked = Picked("gba", rom, "rom.gba", {"title": "Toy", "size": len(rom), "game_code": "ATGE", "region": "US",
                                            "compiler_guess": "AGBCC", "sha1": "toy"}, False)
    net.toy_picked = picked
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


def _named(net, slug):
    return [(r["name"], r["status"]) for _, r in sorted(_rows(net, slug).items())]


PLACED = [("ToyRead", "asm"), ("TimerWait", "asm"), ("TimerDone", "asm")]


def test_import_names_what_only_its_place_proves(tmp_path, monkeypatch):
    """libgcc's float comparisons kept their address names until the background naming, after the first drafts."""
    _placed_table(monkeypatch, _timer_library("Timer"))
    net, slug = _game(tmp_path, monkeypatch, (WAIT, TINY[:2] + bytes(2)))
    assert _named(net, slug)[:3] == PLACED and _named(net, slug)[3][1] == "open"
    meta = json.loads(_rows(net, slug)[CALL]["meta"])
    assert meta["naming"]["original_name"] == f"sub_{CALL:08X}" and meta["verified_assembly"]["placed"]
    assert net.symbols(net.project_row(slug)["id"]).resolve("TimerWait") == CALL  # what a candidate calls it


def test_a_reimport_names_the_library_functions_an_older_app_left(tmp_path, monkeypatch):
    """The background naming runs once a session: a reimport after it left nine proven routines as sub_08022514."""
    _placed_table(monkeypatch, _timer_library("Timer"))
    net, slug = _game(tmp_path, monkeypatch, (WAIT, TINY[:2] + bytes(2)))
    with net.project_store(slug).tx() as db:
        db.execute("UPDATE functions SET status='open', meta=json_object('thumb', json('true')), name=printf('sub_%08X', vram)")
        db.execute("UPDATE symbols SET name=printf('sub_%08X', address) WHERE address BETWEEN ? AND ?", (READ, BASE + 0x200))
    net._syms.clear()
    rom = tmp_path / "toy.gba"
    rom.write_bytes(b"toy")
    monkeypatch.setattr("decompnet.consoles.identify", lambda data: GBA)
    monkeypatch.setattr(type(GBA), "read_game", lambda self, data, name="": net.toy_picked)
    said = []
    net.reimport_rom(slug, rom, confirmed=True, log=said.append)
    assert _named(net, slug)[:3] == PLACED, said
    assert any(str(line).startswith("Gave ") and "library functions their own names" in str(line) for line in said), said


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
    # all of them set aside, so only their proofs say they are the SDK's, and no ARM signature is indexed: named still
    assert [rows[at]["name"] for at in (READ, CALL)] == ["ToyRead", "ToyCall"]
    detail = net.function_detail(slug, rows[READ]["name"], include_hints=False)
    assert detail["display_name"] == "ToyRead"
    assert net.symbols(net.project_row(slug)["id"]).resolve("ToyRead") == READ  # what a candidate calls it


def test_a_proof_under_the_tables_former_name_is_made_again(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    with net.project_store(slug).tx() as db:  # as an app whose table called it otherwise left it
        db.execute("UPDATE functions SET name=printf('sub_%08X', vram), meta=json_set(json_remove(meta, '$.naming'), "
                   "'$.verified_assembly.name', 'ToyParts', '$.verified_assembly.names', json('[\"ToyParts\"]')) WHERE vram=?",
                   (READ,))
        db.execute("UPDATE symbols SET name=? WHERE address=?", (f"sub_{READ:08X}", READ))
    net._syms.clear()
    name_functions(net, slug)
    row = _rows(net, slug)[READ]
    assert (row["name"], json.loads(row["meta"])["verified_assembly"]["name"]) == ("ToyRead", "ToyRead")
    assert discover_known(net, net.project_row(slug)) == 0


def test_the_double_and_float_helpers_have_a_name_each():
    """A game links both, and one name for two functions named neither."""
    lines = sdk_library.TABLE.read_text(encoding="utf-8").splitlines()
    sizes = {(name, size) for size, by_fields in sdk_library.parse(lines).items() for digests in by_fields.values()
             for name, *_ in digests.values() if name.startswith("_fpadd_parts")}
    assert sizes == {("_fpadd_parts_d", 620), ("_fpadd_parts_f", 378)}
    for whole in sdk_library.parse_objects(lines):
        names = {name for name, *_ in whole.members}
        assert "_fpadd_parts" not in names
        assert ("_fpadd_parts_d" in names) <= ("__pack_d" in names) and ("_fpadd_parts_f" in names) <= ("__pack_f" in names)
    for pack, name in (("__pack_d", "_fpadd_parts_d"), ("__pack_f", "_fpadd_parts_f")):
        data = _object([("_fpadd_parts", FILL, len(FILL))], undefined=(pack,))
        assert [entry[2] for entry, _, _ in tool.entries(data)] == [name]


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


def _renamed(net, slug, name, **naming):
    """READ under an invented name, matched, with a caller's C and the shared header using it."""
    source = f"int {name}(void) {{ return 1; }}\n"
    _forget(net, slug, name=name, status="matched", matched_source=source, best_source=source)
    with net.project_store(slug).tx() as db:
        record(db, _rows(net, slug)[READ]["id"], f"sub_{READ:08X}", name, **naming)
        db.execute("UPDATE symbols SET name=? WHERE address=?", (name, READ))
        db.execute("UPDATE functions SET status='matched', matched_source=? WHERE vram=?",
                   (f"int {name}(void);\nint f(void) {{ return {name}(); }} // {name}Old\n", OWN))
    net._syms.clear()


def _judged(net, monkeypatch, refuse=()):
    """The judge's part: which renames leave every match a match (no compiler here)."""
    seen = []

    def regression_test(proj, header, *, sources=None, only=(), **_):
        seen.append(sources)
        return [(r["name"], "differs") for r in only if sources and r["name"] in refuse]
    monkeypatch.setattr(net, "regression_test", regression_test)
    return seen


def test_an_agents_invented_name_gives_way_to_the_sdks(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    _renamed(net, slug, "queueWrite", by="claude-1")
    seen = _judged(net, monkeypatch)
    name_functions(net, slug)
    rows = _rows(net, slug)
    assert (rows[READ]["name"], rows[READ]["status"]) == ("ToyRead", "matched") and seen
    assert rows[READ]["matched_source"] == "int ToyRead(void) { return 1; }\n"
    assert rows[OWN]["matched_source"] == "int ToyRead(void);\nint f(void) { return ToyRead(); } // queueWriteOld\n"
    assert net.symbols(net.project_row(slug)["id"]).resolve("ToyRead") == READ
    with net.project_store(slug).tx() as db:  # an agent that then names it otherwise isn't renamed back and forth
        db.execute("UPDATE functions SET name='readToy' WHERE vram=?", (READ,))
        record(db, rows[READ]["id"], "ToyRead", "readToy", by="claude-1")
    net.__dict__.pop("_sdk_name_checks", None)
    name_functions(net, slug)
    assert _rows(net, slug)[READ]["name"] == "readToy"


def test_a_name_the_user_chose_stays(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    you, agent = net.local_agent("you")[0], net.local_agent("claude-1")[0]
    proj = net.project_row(slug)
    _judged(net, monkeypatch)
    _renamed(net, slug, "queueWrite", by="you")
    name_functions(net, slug)
    assert _rows(net, slug)[READ]["name"] == "queueWrite"
    # renamed before `by` was kept: the rename's event says who did it, and with none nobody can say
    for who, theirs in ((you, True), (agent, False), (None, True)):
        _renamed(net, slug, "queueWrite")
        with net.project_store(slug).tx() as db:
            db.execute("DELETE FROM events WHERE kind='rename'")
            if who:
                net._event(db, proj["id"], who.id, "rename", "3 names")
        assert chosen_by_user(net, proj, _rows(net, slug)[READ]) is theirs


def test_a_rename_that_breaks_a_match_costs_only_itself(tmp_path, monkeypatch, toy):
    net, slug = _game(tmp_path, monkeypatch)
    _renamed(net, slug, "queueWrite", by="claude-1")
    _judged(net, monkeypatch, refuse=("ToyRead",))
    name_functions(net, slug)
    rows = _rows(net, slug)
    assert (rows[READ]["name"], rows[CALL]["name"]) == ("queueWrite", "ToyCall")
    assert rows[READ]["matched_source"] == "int queueWrite(void) { return 1; }\n"


def test_import_and_check_again_set_aside_what_its_place_proves(tmp_path, monkeypatch):
    _placed_table(monkeypatch, _timer_library("Toy"))
    net = RomNetwork(tmp_path / "db", tmp_path)
    read = _caller(0x100, 0x200, 0x03000040)
    rom = bytes(0x100) + read + WAIT + TINY + TINY

    def functions():
        spans = [(0x100, read), (0x138, WAIT), (0x140, TINY[:2]), (0x144, TINY[:2])]
        return [GbaFunction(f"sub_{BASE + at:08X}", BASE + at, at, code, f"\tthumb_func_start sub_{BASE + at:08X}\n",
                            len(code) // 2, True, []) for at, code in spans]

    monkeypatch.setattr(type(GBA), "split_game", lambda self, workdir, *a, **k: SplitResult(
        functions(), [], [Segment("rom", 0, len(rom), BASE)], {}, workdir / "f.cfg", "", "", "gba", 0, "rom.gba"))
    picked = Picked("gba", rom, "rom.gba", {"title": "Toy", "size": len(rom), "game_code": "ATGE", "region": "US",
                                            "compiler_guess": "AGBCC", "sha1": "toy"}, False)
    slug = net.import_split(GBA, picked, toolchain="agbcc", flags=["-O2", "-mthumb-interwork"], log=lambda *_: None)
    wait, done, empty = BASE + 0x138, BASE + 0x140, BASE + 0x144
    rows = _rows(net, slug)
    assert [rows[at]["status"] for at in (wait, done, empty)] == ["asm", "asm", "open"]
    assert all(verified(net.project_row(slug), rows[at]) for at in (wait, done))
    _judged(net, monkeypatch)
    with net.project_store(slug).tx() as db:  # an older import, one of them matched by an agent
        db.execute("UPDATE functions SET status='open', meta=json_object('thumb', json('true'))")
        db.execute("UPDATE functions SET status='matched', matched_source='void f(void) {}' WHERE vram=?", (done,))
    name_functions(net, slug)
    rows = _rows(net, slug)
    assert [(rows[at]["name"], rows[at]["status"]) for at in (wait, done, empty)] == [
        ("ToyWait", "asm"), ("ToyDone", "matched"), (f"sub_{empty:08X}", "open")]
    assert net.sdk_functions(net.project_row(slug))[rows[done]["id"]]["names"] == ["ToyDone"]
    # the library setting gives the C back, and it stays given back
    assert sdk_assembly.choose_c(net, slug, False) >= 1
    discover_known(net, net.project_row(slug))
    assert _rows(net, slug)[wait]["status"] == "open"
