"""Add missed functions, Check again, split and a moved end on a GBA project that exists (app/unlisted_functions.py,
app/reviewed_code.py), in homemade code laid out as in the games that lost functions."""
from __future__ import annotations

import hashlib
import itertools
import json
import struct

import pytest

from decompnet.app import reviewed_code, unlisted_functions
from decompnet.app.engine import RomNetwork
from decompnet.consoles.gba import split
from decompnet.network import NetworkError

BASE = 0x08000000
RETURN = "30bd"  # pop {r4, r5, pc}
PUSH = "30b5"


ARM_CODE = struct.pack("<4I", 0xE92D4010, 0xE3A00001, 0xE8BD4010, 0xE12FFF1E)  # push, mov, pop, bx lr


def bl(at: int, to: int) -> bytes:
    delta = to - at - 4
    return struct.pack("<HH", 0xF000 | delta >> 12 & 0x7FF, 0xF800 | delta >> 1 & 0x7FF)


def words(*values: int) -> bytes:
    return struct.pack(f"<{len(values)}I", *values)


def rom(parts: dict[int, bytes], size: int = 0x800) -> bytes:
    """A cartridge whose ARM start code calls the Thumb function at 0x100 and loops."""
    image = bytearray(b"\xaa" * size)  # (0xAAAA decodes, but never returns)
    start = words(0xEA00002E)
    crt0 = words(0xE59F0008,  # ldr r0, [pc, #8]
                 0xE1A0E00F,  # mov lr, pc
                 0xE12FFF10,  # bx r0
                 0xEAFFFFFB,  # b the first word
                 BASE + 0x101)
    for at, code in {0: start, 0xC0: crt0, **parts}.items():
        image[at:at + len(code)] = code
    return bytes(image)


@pytest.fixture
def game(tmp_path):
    """A project from before: main is matched, `cut` stops before its pool, and two functions are in no list."""
    main = bytes.fromhex(PUSH) + bl(0x102, 0x140) + bytes.fromhex(RETURN)
    stub = bytes.fromhex("7846" "8746")  # mov r0, pc; mov pc, r0
    image = rom({0x100: main, 0x120: bytes.fromhex("0048" "7047") + words(0x1234), 0x140: bytes.fromhex(PUSH + RETURN),
                 0x144: bytes.fromhex(PUSH + "0120" + RETURN),
                 0x1FC: stub, 0x200: ARM_CODE,
                 0x210: bytes.fromhex(PUSH + RETURN),
                 0x300: stub, 0x304: ARM_CODE, 0x314: ARM_CODE,
                 0x400: bytes.fromhex(PUSH + RETURN) * 4})
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    root = tmp_path / "game"
    root.mkdir()
    (root / "rom.gba").write_bytes(image)
    cfg = dict(kind="rom", platform="gba", rom=dict(file="rom.gba", sha1=hashlib.sha1(image).hexdigest()),
               segments=[{"name": "rom", "rom_start": 0, "rom_end": len(image), "vram": BASE}],
               compiler={"toolchain": "agbcc", "flags": []})
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,arch,big_endian,root,config) VALUES(?,?,?,?,?,?)",
                         ("game", "game", "arm", 0, str(root), json.dumps(cfg))).lastrowid
        for name, at, size, status in (("main", 0x100, 8, "matched"), ("cut", 0x120, 4, "open"),
                                       ("stub", 0x1FC, 6, "open"), ("last", 0x210, 4, "open"),
                                       ("mixed", 0x300, 0x24, "open"), ("helpers", 0x400, 16, "open")):
            fn = split.discovered_function(image, at, size, name, "rom", True)
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,asm,relocs,unit,vram,rom_offset,status,"
                       "meta,best_source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (pid, name, size, size // 2, fn.code, fn.asm, "[]", "rom", BASE + at, at, status,
                        json.dumps({"thumb": True}), "int main(void);" if name == "main" else None))
    yield net, image
    if hasattr(net, "autosave"):
        net.autosave.close()


def rows(net):
    return {r["name"]: dict(r) for r in net.store.all("SELECT * FROM functions ORDER BY vram")}


def test_missed_functions_are_added_and_existing_ones_stay_as_they_are(game):
    net, _ = game
    before = rows(net)
    said = unlisted_functions.said(net, net.project_row("game"), lambda line: None)
    assert "missing here" in said and "sub_08000140" in said and "Add missed functions" in said
    assert rows(net) == before  # Check again only says so
    result = net.find_missed_functions("game", lambda line: None)
    after = rows(net)
    assert {"sub_080000C0", "sub_08000140", "sub_08000144"} <= {f["name"] for f in result["added"]}
    assert all(after[name] == before[name] for name in before)
    assert json.loads(after["sub_080000C0"]["meta"])["thumb"] is False
    assert {"function": "cut", "at": BASE + 0x128, "fix": "end", "what": "its code and data end at 0x08000128, not at 0x08000124"} \
        in result["review"]
    again = net.find_missed_functions("game", lambda line: None)
    assert not again["added"]


def test_a_shared_room_and_another_rom_add_nothing(game, monkeypatch):
    net, image = game
    monkeypatch.setitem(net.rooms, "game", object())
    with pytest.raises(NetworkError, match="shared room"):
        net.find_missed_functions("game", lambda line: None)
    monkeypatch.undo()
    root = net.project_row("game", sync=False)["root"]
    open(f"{root}/rom.gba", "wb").write(image + b"\0")
    with pytest.raises(NetworkError, match="isn't the one"):
        net.find_missed_functions("game", lambda line: None)


def test_arm_code_listed_as_the_end_of_a_thumb_stub_is_split_off_whole(game):
    net, _ = game
    agent, _ = net.local_agent("you")
    assert net.split_function(agent, "game", "stub", hex(BASE + 0x200), "arm_part").startswith("✅")
    after = rows(net)
    assert after["stub"]["size"] == 4
    assert (after["arm_part"]["size"], json.loads(after["arm_part"]["meta"])["thumb"]) == (16, False)
    ranges = net.cfg(net.project_row("game")).get("compiler_ranges")
    assert any(r["start"] <= BASE + 0x200 < r["end"] for r in ranges)


def test_arm_functions_inside_a_listed_thumb_one_are_split_off_one_after_the_other(game):
    net, _ = game
    net.split_rom_by_you("game", "mixed", hex(BASE + 0x304), "first")
    net.split_rom_by_you("game", "first", hex(BASE + 0x314), "second")
    after = rows(net)
    assert [(after[n]["vram"] - BASE, after[n]["size"], json.loads(after[n]["meta"])["thumb"])
            for n in ("mixed", "first", "second")] == [(0x300, 4, True), (0x304, 16, False), (0x314, 16, False)]


def _move(net, name: str, end: int):
    return reviewed_code.run(net, "game", [{"function": name, "end": BASE + end, "reason": "its pool"}], lambda line: None)


def test_a_listed_end_moves_to_where_the_code_ends_and_keeps_the_saved_c(game):
    net, image = game
    with net.store.tx() as db:
        db.execute("UPDATE functions SET best_source='int cut(void);' WHERE name='cut'")
    before = rows(net)
    assert _move(net, "cut", 0x128)["recovered"] == [{"function": "cut", "old_size": 4, "size": 8}]
    after = rows(net)
    assert after["cut"]["target"] == image[0x120:0x128] and after["cut"]["status"] == "open"
    assert any("int cut(void);" in r["text"] for r in net.store.all("SELECT text FROM notes"))
    assert all(after[name] == before[name] for name in before if name != "cut")


@pytest.mark.parametrize("name, end, why", [
    ("main", 0x110, "matched"),  # its extent is proven
    ("cut", 0x126, "doesn't end at"),  # inside its pool
    ("cut", 0x142, "overlaps|doesn't end at"),
    ("stub", 0x212, "overlaps"),  # another function is there
])
def test_an_end_the_code_does_not_prove_changes_nothing(game, name, end, why):
    net, _ = game
    before = rows(net)
    with pytest.raises(NetworkError, match=why):
        _move(net, name, end)
    assert rows(net) == before


@pytest.mark.parametrize("name, order", [("mixed", o) for o in itertools.permutations((0x304, 0x314))]
                         + [("helpers", o) for o in itertools.permutations((0x404, 0x408, 0x40C))])
def test_every_split_of_one_function_goes_to_the_one_that_has_the_address_now(game, name, order):
    # The review list names the listed function for each: the second click added a function over the first one's piece.
    net, _ = game
    end = {"mixed": 0x324, "helpers": 0x410}[name]
    for at in order:
        assert net.split_rom_by_you("game", name, hex(BASE + at)).startswith("✅ split")
    starts = [{"mixed": 0x300, "helpers": 0x400}[name], *sorted(order), end]
    pieces = [(r["vram"] - BASE, r["vram"] - BASE + r["size"]) for r in rows(net).values() if starts[0] <= r["vram"] - BASE < end]
    assert pieces == list(zip(starts, starts[1:]))


def test_an_agents_split_leaves_a_function_another_agent_works_on(game):
    net, _ = game
    agent, _ = net.local_agent("one")
    other, _ = net.local_agent("two")
    net.split_function(agent, "game", "helpers", hex(BASE + 0x404), "second")
    second = rows(net)["second"]
    with net.store.tx() as db:
        db.execute("INSERT INTO claims(function_id,agent_id,claimed_at,expires_at) VALUES(?,?,0,9e9)", (second["id"], other.id))
    with pytest.raises(NetworkError, match="second, which another agent"):
        net.split_function(agent, "game", "helpers", hex(BASE + 0x408), "third")
    assert net.split_function(other, "game", "helpers", hex(BASE + 0x408), "third").startswith("✅ split: second")


def test_no_added_function_takes_the_bytes_of_a_listed_one(game):
    net, image = game
    fn = split.discovered_function(image, 0x20C, 8, "over", "rom", True)
    before = rows(net)
    with pytest.raises(NetworkError, match="would overlap last"):
        net._add_function(net.project_row("game"), before["cut"], fn, net.symbols(1), None, "over")
    assert rows(net) == before


# push {r4, r5}; ldr r0, [pc, #0]; pop {r4, r5, pc}; .word 0x08000301 | the word's second half is listed as a function
SPLIT_WORD = bytes.fromhex(PUSH + "0148" + RETURN + "0000") + words(BASE + 0x301)


@pytest.fixture
def halves(game):
    """`owner` ends in the middle of the constant it loads, `half` is that constant's last two bytes, and the two bytes
    between them are in no function."""
    net, image = game
    root = net.project_row("game", sync=False)["root"]
    image = image[:0x500] + SPLIT_WORD + bytes.fromhex(PUSH + RETURN) + image[0x510:]
    open(f"{root}/rom.gba", "wb").write(image)
    with net.store.tx() as db:
        cfg = json.loads(db.execute("SELECT config FROM projects").fetchone()[0])
        cfg["rom"]["sha1"] = hashlib.sha1(image).hexdigest()
        db.execute("UPDATE projects SET config=?", (json.dumps(cfg),))
        for name, at, size in (("owner", 0x500, 8), ("half", 0x50A, 2)):
            fn = split.discovered_function(image, at, size, name, "rom", True)
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,asm,relocs,unit,vram,rom_offset,status,"
                       "meta,best_source) VALUES(1,?,?,?,?,?,'[]','rom',?,?,'open',?,?)",
                       (name, size, size // 2, fn.code, fn.asm, BASE + at, at, json.dumps({"thumb": True}),
                        f"int {name}(void);"))
    return net, image


def test_a_join_takes_in_the_bytes_between_when_the_code_proves_the_whole_function(halves):
    net, image = halves
    assert "12 bytes" in net.join_rom_functions("game", ["owner", "half"], "one constant, cut in two")
    after = rows(net)
    owner = after["owner"]
    assert "half" not in after
    assert owner["target"] == image[0x500:0x50C] and owner["size"] == 12 and owner["n_insns"] == 6
    assert ".4byte" in owner["asm"] and "08000301" in owner["asm"].upper()
    assert [r[0] for r in json.loads(owner["relocs"])] == [8]  # the constant, which neither piece had whole
    assert [p["name"] for p in json.loads(owner["meta"])["joined_from"]] == ["owner", "half"]
    notes = [n["text"] for n in net.store.all("SELECT text FROM notes")]
    assert any("int owner(void);" in n for n in notes) and any("int half(void);" in n for n in notes)


def test_a_join_across_a_gap_the_code_does_not_prove_changes_nothing(halves):
    net, _ = halves
    before = rows(net)
    with pytest.raises(NetworkError, match="doesn't show that it runs to 0x08000202"):
        net.join_rom_functions("game", ["cut", "stub"], "a guess")
    assert rows(net) == before


def test_a_join_never_swallows_a_function_between_the_pieces(halves):
    net, image = halves
    with net.store.tx() as db:
        db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,asm,relocs,unit,vram,rom_offset,status,meta)"
                   " VALUES(1,'between',2,1,?,'','[]','rom',?,?,'matched','{}')", (image[0x508:0x50A], BASE + 0x508, 0x508))
    before = rows(net)
    with pytest.raises(NetworkError, match="between lies between the pieces"):
        net.join_rom_functions("game", ["owner", "half"], "one constant, cut in two")
    assert rows(net) == before
