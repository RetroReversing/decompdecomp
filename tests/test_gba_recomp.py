"""gba-recomp from the project's split (consoles/gba/recomp.py, app/recompile.py): the label file, the build and its
check, and playing it, through a stand-in for the program; and a real run when the tool is installed (CI has none)."""
import hashlib
import json
import os
import shutil
import sys
import threading
import time
import tomllib
from pathlib import Path

import pytest

from decompnet import consoles, toolchains
from decompnet.app import recompile, recompile_review
from decompnet.app.engine import RomNetwork
from decompnet.arch import arm_flow
from decompnet.consoles.gba import discover, recomp
from decompnet.network import NetworkError
from decompnet.port.readiness import describe, readiness
from decompnet.port.wasm import play as games
from decompnet.rom import split

BASE = 0x08000000
quiet = lambda *a: None  # noqa: E731


def homemade_rom() -> bytes:
    """ARM code at the start branches over the header to code that calls a Thumb function, forever."""
    rom = bytearray(0x400)
    def put(at, *words):
        for i, word in enumerate(words):
            rom[at + 4 * i:at + 4 * i + 4] = word.to_bytes(4, "little")
    put(0, 0xEA00002E)                       # b 0xC0
    put(0xC0, 0xE28F0011,                    # add r0, pc, #0x11 (0xD9: the Thumb function)
        0xE28FE000,                          # add lr, pc, #0 (0xCC)
        0xE12FFF10,                          # bx r0
        0xEAFFFFFB,                          # b 0xC0
        0, 0)
    rom[0xD8:0xDC] = bytes.fromhex("07207047")  # movs r0, #7; bx lr
    rom[0xB2] = 0x96
    rom[0xBD] = (-(sum(rom[0xA0:0xBD]) + 0x19)) & 0xFF
    return bytes(rom)


FUNCTIONS = [("start", 0xC0, 0x18, False), ("seven", 0xD8, 4, True)]


@pytest.fixture
def project(tmp_path, monkeypatch):
    image = homemade_rom()
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    root = tmp_path / "game"
    root.mkdir()
    (root / "rom.gba").write_bytes(image)
    cfg = dict(kind="rom", platform="gba", rom=dict(file="rom.gba", sha1=hashlib.sha1(image).hexdigest()),
               segments=[], compiler={"toolchain": "agbcc", "flags": []})
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,arch,big_endian,root,config) VALUES(?,?,?,?,?,?)",
                         ("game", "game", "arm", 0, str(root), json.dumps(cfg))).lastrowid
        for name, at, size, thumb in FUNCTIONS:
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,vram,rom_offset,status,meta) "
                       "VALUES(?,?,?,?,?,?,?,?)", (pid, name, size, size // (2 if thumb else 4), BASE + at, at, "open",
                                                   json.dumps({"thumb": thumb})))
    monkeypatch.setattr(recomp, "cache_folder", lambda: tmp_path / "cache" / recomp.CACHE_REV)
    yield net, root
    games.stop("game")
    if hasattr(net, "autosave"):
        net.autosave.close()


STAND_IN = """#!{python}
import pathlib, sys, time
verb, mode = sys.argv[1], pathlib.Path(__file__).with_name('mode').read_text()
out = pathlib.Path('out')
if verb == 'build':
    if mode == 'hang':
        print('started', flush=True); time.sleep(60)
    if mode == 'broken':
        print('cc failed on out/rom.0.c'); sys.exit(1)
    out.mkdir()
    sys.stderr.write('\\r\\x1b[K  [#..]  42%  forging native code')
    (out / 'rom.0.c').write_text('uint32_t b_080000c0_a() {{}}')
    # ten files: the table is in the last by number, not by name
    for i in range(1, 11):
        (out / f'rom.{{i}}.c').write_text('{{ 0x080000c0u, b_080000c0_a }},' if i == 10 else '')
    (out / '{library}').write_bytes(b'library')
elif verb == 'verify':
    print('verify MISMATCH interp=1 recomp=2' if mode == 'differs' else 'verify MATCH interp=1 recomp=1')
    sys.exit(mode == 'differs')
elif verb == 'runc':
    print('frames: 600 hash: 1 native_blocks: 50 fallback_steps: 3')
elif verb == 'play':
    if mode == 'broken':
        print('no window server'); sys.exit(1)
    print('STATUS playing', flush=True); time.sleep(60)
"""


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip("the stand-in is a script")
    folder = tmp_path / "tool"
    folder.mkdir()
    program = folder / "recomp"
    program.write_text(STAND_IN.format(python=sys.executable, library=recomp.library(Path()).name))
    program.chmod(0o755)
    (folder / "mode").write_text("")
    monkeypatch.setattr(toolchains, "ensure", lambda tid, log=print: folder)
    monkeypatch.setattr(toolchains, "binary", lambda tid: program)
    return folder / "mode"


def test_the_split_becomes_its_label_file():
    rom = homemade_rom()
    data = tomllib.loads(recomp.labels(rom, [{"name": n, "vram": BASE + at, "size": size, "thumb": thumb}
                                             for n, at, size, thumb in FUNCTIONS]))
    assert (data["format"], data["version"]) == ("gba-labels", 2)
    assert data["image"]["sha256"] == hashlib.sha256(rom).hexdigest()
    assert data["functions"] == [
        {"name": "start", "address": BASE + 0xC0, "end": BASE + 0xD8, "mode": "arm"},
        {"name": "seven", "address": BASE + 0xD8, "end": BASE + 0xDC, "mode": "thumb"}]


def test_gba_recomp_is_pinned_for_each_system():
    tc = toolchains.get("gba-recomp")
    assert tc.binary_name == "recomp" and not tc.proprietary
    assert sorted(p for part in tc.parts for p in part["platforms"]) == ["linux-x86_64", "macos-arm64", "macos-x86_64",
                                                                         "windows-x86_64"]
    assert all(len(part["sha256"]) == 64 for part in tc.parts)


def test_recompile_counts_what_was_translated_and_compares_the_pictures(project, stand_in):
    net, root = project
    with net.progress.view():
        before = readiness(net, "game")
    assert before["recomp"] is None and before["recomp_available"] and before["recompiler"]["name"] == "gba-recomp"
    seen = []
    log = type("Log", (), {"__call__": lambda self, line: None, "progress": lambda self, value: seen.append(value)})()
    summary = recompile.run(net, "game", log)
    assert {"phase": "forging native code", "done": 42, "total": 100} in seen
    assert (summary["functions"], summary["succeeded"], summary["files"]) == (2, 1, 11)
    assert [r["name"] for r in summary["refused"]] == ["seven"]
    assert summary["check"] == {"frames": 600, "match": True, "native_blocks": 50, "fallback_steps": 3}
    with net.progress.view():
        report = readiness(net, "game")
    assert report["recomp"]["tool"] == "gba-recomp" and report["recomp"]["stubs"] == 1
    assert "played 600 frames recompiled and interpreted: same picture, 3 instructions interpreted" in describe(report)
    mode, _ = report["build_modes"]  # (the other plays the matched C: tests/test_gba_matched.py)
    [runtime] = mode["runtimes"]
    assert mode["id"] == "recompiled" and runtime["playable"] and not runtime["exportable"]

    stand_in.write_text("differs")
    assert recompile.run(net, "game", quiet)["check"]["match"] is False, "a different picture is a result to show"


def test_a_failed_build_says_why_and_leaves_no_summary(project, stand_in):
    net, root = project
    recompile.run(net, "game", quiet)
    stand_in.write_text("broken")
    with pytest.raises(NetworkError, match="(?s)C compiler|Command Line Tools.*cc failed"):
        recompile.run(net, "game", quiet)
    assert recomp.load(root) is None


def test_stop_ends_the_build(project, stand_in):
    net, root = project
    stand_in.write_text("hang")
    log = type("Log", (), {"__call__": lambda self, line: None})()
    log.cancel_event = threading.Event()
    threading.Timer(0.5, log.cancel_event.set).start()
    started = time.monotonic()
    with pytest.raises(NetworkError, match="Stopped"):
        recompile.run(net, "game", log)
    assert time.monotonic() - started < 30


def test_play_translates_once_and_stops(project, stand_in):
    net, root = project
    result = recompile.play(net, "game", quiet)
    assert result["native"] and "gba-recomp" in result["message"]
    made = recomp.load(root)["at"]
    assert games.running_result("game") == {"url": None, "native": True}
    place = next(p for p in recomp.cache_folder().iterdir() if p.suffix != ".decompdecomp")
    assert place.stem == hashlib.sha256(homemade_rom()).hexdigest() and place.read_bytes() == b"library"
    assert games.stop("game") and games.running_result("game") is None

    recompile.play(net, "game", quiet)
    assert recomp.load(root)["at"] == made, "the translation is kept for the next Play"
    games.stop("game")
    stand_in.write_text("broken")
    with pytest.raises(NetworkError, match="didn't start. no window server"):
        recompile.play(net, "game", quiet)
    assert games.running_result("game") is None


def test_another_rom_or_release_is_translated_again(project, stand_in):
    net, root = project
    summary = recompile.run(net, "game", quiet)
    cfg = {"rom": {"file": "rom.gba"}}
    assert not recomp.needs_recompile(summary, cfg, root)
    assert recomp.needs_recompile({**summary, "cache_rev": "t4"}, cfg, root)
    assert recomp.needs_recompile({**summary, "image_sha1": "0" * 40}, cfg, root)
    recomp.library(recomp.folder(root)).unlink()
    assert recomp.needs_recompile(summary, cfg, root)


def test_a_translation_the_user_made_is_left_alone(project, stand_in):
    net, root = project
    recompile.run(net, "game", quiet)
    place = recomp.cache_folder() / (hashlib.sha256(homemade_rom()).hexdigest() + recomp.library(root).suffix)
    place.parent.mkdir(parents=True)
    place.write_bytes(b"theirs")
    recomp.offer_library(root / "rom.gba", recomp.folder(root), quiet)
    assert place.read_bytes() == b"theirs"


def test_every_recompiler_says_what_the_porting_tab_shows():
    for console in consoles.CONSOLES:
        if console.recompiler is not None:
            about = recompile.about(console)
            assert about["name"] and about["about"] and about["eta"], console.id
            assert about["plays"] == (console.id == "gba")


@pytest.mark.skipif(toolchains.installed("gba-recomp") is None or shutil.which("cc") is None,
                    reason="needs the gba-recomp tool and a C compiler")
def test_the_real_tool_translates_a_homemade_rom(project):
    net, root = project
    summary = recompile.run(net, "game", quiet)
    assert summary["succeeded"] == 2 and summary["refused"] == []
    assert summary["check"]["match"] is True and summary["check"]["fallback_steps"] == 0


# ---------------------------------------------------------------------------- the functions the split doesn't list

# From 0xC0, assembled with `arm-none-eabi-as -mcpu=arm7tdmi` and linked at 0x08000000. `start` (ARM) calls
# `thumb_main` through a register and `arm_main` with `bl`; `arm_main` calls `arm_callee`; `thumb_main` calls
# `thumb_callee`, loads `callback`'s address, and calls `from_table` through a table word; call_r0/call_r1 are thunks.
CALLS = bytes.fromhex(
    "0c009fe50fe0a0e110ff2fe1010000ebfaffffeaf500000810402de9010000eb"
    "1040bde81eff2fe10700a0e3010080e21eff2fe110b500f00ff80549096800f0"
    "16f8044800f012f810bc01bc0047c046300100082101000800b5012002bc0847"
    "0220704700b5032002bc08470047084725010008")
LISTED = [("start", 0xC0, 0x18, False), ("thumb_main", 0xF4, 0x24, True), ("call_r0", 0x12C, 2, True),
          ("call_r1", 0x12E, 2, True)]
UNLISTED = {0xD8: (16, False), 0xE8: (12, False), 0x118: (8, True), 0x120: (4, True), 0x124: (8, True)}


def calls_rom() -> bytes:
    rom = bytearray(homemade_rom())
    rom[0xC0:0xC0 + len(CALLS)] = CALLS
    return bytes(rom)


def listed(without=()):
    return [{"name": n, "vram": BASE + at, "size": size, "thumb": thumb} for n, at, size, thumb in LISTED
            if n not in without]


def translated_keys():
    """What gba-recomp translates here: every entry, and (as it does) blocks that are no function at all."""
    keys = {BASE + at | thumb for _, at, _, thumb in LISTED} | {BASE + at | thumb for at, (_, thumb) in UNLISTED.items()}
    junk = {BASE + 0xD4, BASE + 0xE0, BASE + 0x108 | 1, BASE + 0x110 | 1, BASE + 0x130 | 1, 0x03000100 | 1, 0x02000000}
    return keys | junk


def test_what_the_translation_reached_and_the_split_lacks_is_offered_with_its_evidence():
    found = discover.discover(calls_rom(), listed(), translated_keys())
    assert {f["rom"]: (f["size"], f["thumb"]) for f in found} == UNLISTED
    why = {f["rom"]: f["why"] for f in found}
    assert why[0xD8] == "called from start" and why[0xE8] == "called from sub_080000D8", "followed into what it found"
    assert why[0x118] == "called from thumb_main" and why[0x120] == "thumb_main loads its address"
    assert why[0x124] == "the table word at 0x08000130 holds its address"
    assert discover.ram_blocks(translated_keys()) == 2


def test_an_intact_split_and_untranslated_code_offer_nothing():
    whole = listed() + [{"name": f"sub_{at:X}", "vram": BASE + at, "size": size, "thumb": thumb}
                        for at, (size, thumb) in UNLISTED.items()]
    assert discover.discover(calls_rom(), whole, translated_keys()) == []
    assert discover.discover(calls_rom(), listed(), {BASE + at | thumb for _, at, _, thumb in LISTED}) == []
    # the wrong mode isn't the function
    assert discover.discover(calls_rom(), listed(), {BASE + 0x118, BASE + 0xD8 | 1}) == []


@pytest.mark.parametrize("code,size", [
    ("00b5012002bc0847", 8),          # push; movs; pop; bx
    ("00b501200120", None),           # runs off the end
    ("00b5fff7feff", None),           # ends in a call that may never return
    ("fee7", None),                   # a loop: never returns
    ("20bd", None),                   # returns with what nothing pushed
])
def test_only_code_that_reads_as_a_whole_function_is_taken(code, size):
    rom = bytes.fromhex(code)
    assert discover.extent(rom, BASE, True, BASE + len(rom)) == size


def test_a_call_through_a_register_comes_back():
    code = bytes.fromhex("fe46" "1847" "7047")  # mov lr, pc; bx r3; bx lr
    flow = arm_flow.read(code, BASE, True)
    assert BASE + 4 in flow.reached and flow.reached[BASE + 2].call


@pytest.fixture
def reviewed(project):
    """The homemade project on the calls ROM, with a saved report of what gba-recomp found."""
    net, root = project
    image = calls_rom()
    (root / "rom.gba").write_bytes(image)
    proj = net.project_row("game", sync=False)
    cfg = {**net.cfg(proj), "rom": {"file": "rom.gba", "sha1": hashlib.sha1(image).hexdigest()},
           "segments": [{"name": "rom", "rom_start": 0, "rom_end": len(image), "vram": BASE}]}
    store = net.project_store(proj["id"])
    with net.store.tx() as db:
        db.execute("UPDATE projects SET config=? WHERE slug='game'", (json.dumps(cfg),))
    with store.tx() as db:
        db.execute("DELETE FROM functions WHERE project_id=?", (proj["id"],))
        for f in listed():
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,target,vram,rom_offset,status,meta) "
                       "VALUES(?,?,?,?,?,?,?,?,?)", (proj["id"], f["name"], f["size"], 1,
                                                     image[f["vram"] - BASE:f["vram"] - BASE + f["size"]], f["vram"],
                                                     f["vram"] - BASE, "open", json.dumps({"thumb": f["thumb"]})))
    out = recomp.folder(root)
    out.mkdir(parents=True)
    summary = {"at": 1.0, "found": discover.discover(image, listed(), translated_keys()), "ram_blocks": 2,
               "image_sha1": hashlib.sha1(image).hexdigest(), "functions": 4, "succeeded": 4, "refused": [],
               "runtime": [], "errors": [], "error_count": 0, "files": 1, "folder": str(out), "check": None}
    (out / "recomp.json").write_text(json.dumps(summary))
    return net, root, image, summary


def review_log():
    log = type("Log", (), {"__call__": lambda self, line: None})()
    log.progress = lambda value: None
    log.check_cancel = lambda: None
    return log


def test_found_functions_are_reviewed_and_added_in_their_mode(reviewed):
    net, root, image, summary = reviewed
    proj = net.project_row("game", sync=False)
    rows = recompile_review.findings(net, proj, summary)
    assert [r["blocked"] for r in rows] == [""] * 5 and not any(r["outside_range"] for r in rows)
    with net.progress.view():
        report = readiness(net, "game")
    assert report["recomp"]["found"] == 5 and report["recomp"]["ram_blocks"] == 2
    assert "2 translated blocks are code copied to RAM" in describe(report)
    arm = recompile_review.preview(net, proj, 1.0, BASE + 0xD8)["assembly"]
    assert arm.startswith("ARM code") and "080000DC  bl #0x80000e8" in arm
    thumb = recompile_review.preview(net, proj, 1.0, BASE + 0x124)["assembly"]
    assert thumb.startswith("Thumb code") and "08000124  push {lr}" in thumb
    with pytest.raises(NetworkError, match="gba-recomp report changed"):
        recompile_review.add(net, "game", 0.5, [BASE + 0x118], review_log())

    added = recompile_review.add(net, "game", 1.0, [BASE + at for at in UNLISTED], review_log())["added"]
    assert len(added) == 5
    store = net.project_store(proj["id"])
    for at, (size, thumb) in UNLISTED.items():
        row = store.one("SELECT * FROM functions WHERE project_id=? AND vram=?", proj["id"], BASE + at)
        assert (row["size"], row["rom_offset"], row["status"]) == (size, at, "open")
        assert row["target"] == image[at:at + size] and json.loads(row["meta"])["thumb"] is thumb
        assert ("thumb_func_start" if thumb else "arm_func_start") in row["asm"]
    ranges = net.cfg(net.project_row("game"))["compiler_ranges"]
    assert [(r["start"], r["toolchain"]) for r in ranges] == [(BASE + 0xD8, "agbcc_arm"), (BASE + 0xE8, "agbcc_arm")]
    assert all(r["added"] for r in recompile_review.findings(net, net.project_row("game"), summary))

    # a fresh split of the same ROM keeps them, in the modes they were added in
    result = split.SplitResult([], [], [split.Segment("rom", 0, len(image), BASE)], {}, root / "x", "", "", "gba", 0, "r")
    recompile_review.keep_reviewed_on_reimport(net, net.project_row("game"), result, image,
                                               hashlib.sha1(image).hexdigest(), lambda line: None)
    assert {(fn.rom, fn.size, fn.thumb) for fn in result.functions} == {(a, s, t) for a, (s, t) in UNLISTED.items()}


@pytest.mark.skipif(toolchains.installed("gba-recomp") is None or shutil.which("cc") is None,
                    reason="needs the gba-recomp tool and a C compiler")
def test_the_real_tool_finds_exactly_the_missing_functions(tmp_path):
    (tmp_path / "rom.gba").write_bytes(calls_rom())
    functions = [{**f, "rom": f["vram"] - BASE} for f in listed()]
    summary = recomp.recompile(toolchains.binary("gba-recomp"), tmp_path / "rom.gba", [], functions, tmp_path / "out",
                               quiet)
    assert {f["rom"]: (f["size"], f["thumb"]) for f in summary["found"]} == UNLISTED
    assert summary["check"]["match"] is True
    whole = functions + [{**f, "rom": f["rom"]} for f in summary["found"]]
    assert recomp.recompile(toolchains.binary("gba-recomp"), tmp_path / "rom.gba", [], whole, tmp_path / "out",
                            quiet)["found"] == []
