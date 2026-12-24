"""Third-party libraries are recognised by the text they carry, and by functions whose source is published. The
images here are homemade; the lines in them are the libraries' own version strings."""
from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import consoles
from decompnet.app import third_party
from decompnet.app.sdk_names import name_functions
from decompnet.app.third_party import MARKERS, find
from decompnet.consoles.gba import GBA, sdk_library

from .test_gba_sdk_library import FILL, OWN, _game, _object, _rows, tool

GAX = b"GAX Sound Engine v2.01b (Jun 22 2001) \xa9 Shin'en Multimedia. Code: B.Wodok"
KRAWALL = b"$Id: Krawall $Id: version.h 8 2005-04-21 12:24:45Z seb $"
ALL = (*MARKERS, *GBA.third_party_markers)


@pytest.mark.parametrize("text,title", [
    (GAX, "GAX Sound Engine 2.01b (Jun 22 2001)"),
    (b"GAX Sound Engine 3.03A-NJ (Mar  9 2004) \xa9 Shin'en Multimedia. Code: B.Wodok",
     "GAX Sound Engine 3.03A-NJ (Mar 9 2004)"),
    (KRAWALL, "Krawall (2005-04-21)"),
    (b"$Id: Krawall $Date: 2003/09/01 06:51:01 $", "Krawall (2003/09/01)"),
    (b"LS_Play (C) Logik State 2003 www.LogikState.com", "LS_Play (2003)"),
    (b"GBAModPlay (C) Logik State 2002 www.logikstate.com", "GBAModPlay (2002)"),
    (b"Sonix Sound System for GBA v1.096 + GSM (c)2002-2003 Cosmigo GmbH", "Sonix Sound System 1.096 + GSM"),
    (b"Sonix Sound System for GBA v1.09c (c)2002-2003 Cosmigo GmbH", "Sonix Sound System 1.09c"),
    (b"\x05\0\x02\0*maxmod*", "Maxmod"),
    (b" inflate 1.1.3 Copyright 1995-1998 Mark Adler ", "zlib 1.1.3"),
    (b" deflate 1.2.11 Copyright 1995-2017 Jean-loup Gailly and Mark Adler ", "zlib 1.2.11"),
    (b"$Lua: Lua 5.0 Copyright (C) 1994-2003 Tecgraf, PUC-Rio $", "Lua 5.0"),
])
def test_a_library_is_told_by_its_own_line(text, title):
    entry, = find(bytes(64) + text + b"\0" + bytes(64), ALL)
    assert third_party.title(entry) == title
    assert 64 <= entry["places"][0] < 64 + len(text)


@pytest.mark.parametrize("text", [
    b"Was soll der Krawall?", b"Krawall GBA (c) by its author", b"Music made with GAX Sound Engine",
    b"GAX Sound Engine", b"Sonix Sound System", b"Logik State", b"maxmod", b'if _VERSION ~= "Lua 5.3" then',
    b"zlib 1.1.3", b"inflate 1.1.3", b"Thanks to Mark Adler and Jean-loup Gailly",
])
def test_game_text_and_credits_are_no_library(text):
    assert find(bytes(16) + text + b"\0" * 16, ALL) == []


def test_each_version_is_listed_once_with_its_places():
    found = find(GAX + bytes(8) + GAX + GAX.replace(b"2.01b", b"3.05"), ALL)
    assert [(entry["version"], entry["places"]) for entry in found] == [
        ("2.01b", [0, len(GAX) + 8]), ("3.05", [2 * len(GAX) + 8])]


def test_only_the_gba_looks_for_the_libraries_made_for_it():
    assert find(GAX + KRAWALL, (*MARKERS, *consoles.get("n64").third_party_markers)) == []


def _carry(net, slug, text):
    """The project's game with `text` after its code, as another game would have it."""
    path = third_party.original_image(net, net.project_row(slug))
    path.write_bytes(path.read_bytes() + text)


def test_check_again_finds_shows_and_forgets(tmp_path, monkeypatch):
    net, slug = _game(tmp_path, monkeypatch)
    assert net.overview(slug)["third_party"] == "None recognised"  # the import looked
    before = {at: (row["name"], row["status"]) for at, row in _rows(net, slug).items()}
    _carry(net, slug, GAX)
    said = net.recheck(slug, log=lambda *_: None)
    assert "third-party code in the game: GAX Sound Engine 2.01b (Jun 22 2001)" in said
    shown = net.overview(slug)["third_party"]
    assert "by Shin'en Multimedia, sound engine" in shown and "which functions are its isn't known" in shown
    text = net._brief(net._function(before[OWN][0], slug), None, "FUNCTION")
    assert "Third-party code in this game: GAX Sound Engine 2.01b" in text
    # its text proves no function: none is named or set aside for it
    assert {at: (row["name"], row["status"]) for at, row in _rows(net, slug).items()} == before
    assert "third-party" not in (net.recheck(slug, log=lambda *_: None) or "")


def test_an_older_project_is_looked_at_once_after_an_update(tmp_path, monkeypatch):
    net, slug = _game(tmp_path, monkeypatch)
    net.recheck(slug, log=lambda *_: None)
    _carry(net, slug, KRAWALL)
    assert "Krawall" not in (net.recheck(slug, log=lambda *_: None, only_if_updated=True) or "")  # this version looked
    net._update_cfg(slug, lambda cfg: cfg.pop(third_party.KEY))
    assert net.overview(slug)["third_party"].startswith("Not looked for yet")
    assert "Krawall (2005-04-21)" in net.recheck(slug, log=lambda *_: None, only_if_updated=True)


def test_a_game_file_that_is_gone_keeps_what_was_found(tmp_path, monkeypatch):
    net, slug = _game(tmp_path, monkeypatch)
    _carry(net, slug, KRAWALL)
    assert third_party.refresh(net, net.project_row(slug))
    third_party.original_image(net, net.project_row(slug)).unlink()
    assert third_party.refresh(net, net.project_row(slug)) is None
    assert "Krawall" in third_party.facts(net.cfg(net.project_row(slug)))


def test_a_published_librarys_function_is_its_not_the_sdks(tmp_path, monkeypatch):
    body = FILL + FILL[:-2] + bytes.fromhex("7047")
    entry, = (e for e, _, _ in tool.entries(_object([("mixToy", body, len(body))])))
    whole = (*entry[:3], False, ())  # assembly, with nothing for a linker to write
    table = sdk_library.parse([tool._line(whole, {"Krawall"})])
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    identity = sdk_library.identify(body)
    assert (identity["corpus"], identity["third_party"]) == ("Krawall (third-party library)", "Krawall")
    assert "SDK" not in identity["evidence"]
    net, slug = _game(tmp_path, monkeypatch)
    with net.project_store(slug).tx() as db:
        row = db.execute("SELECT id FROM functions WHERE vram=?", (OWN,)).fetchone()
        db.execute("UPDATE functions SET meta=? WHERE id=?",
                   (json.dumps({"verified_assembly": {"third_party": "Krawall"}}), row["id"]))
    third_party.refresh(net, net.project_row(slug))  # told by the function, without any text in the game
    assert "Krawall by Sebastian Kienzl, module player (1 of the project's functions is its" in \
        third_party.facts(net.cfg(net.project_row(slug)))


def test_the_shipped_third_party_table_holds_hashes_and_names_only():
    lines = sdk_library.THIRD_PARTY_TABLE.read_text(encoding="utf-8").splitlines()
    assert "published source" in lines[0] and "no code" in lines[0]
    seen = {}
    for line in lines:
        if line.startswith(("#", sdk_library.OBJECT)):
            continue
        digest, size, name, made, fields, library = line.split("\t")
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and re.fullmatch(r"\w+", name) and made == "asm"
        assert library in sdk_library.THIRD_PARTY
        assert int(size) - (0 if fields == "-" else 4 * len(fields.split(","))) >= 32, name
        seen.setdefault(library, set()).add(name)
    assert {"mixStereo", "mixLeftHQ", "mixBias"} <= seen["Krawall"] and {"mmMixerMix", "mmVBlank"} <= seen["Maxmod"]
    # one body, one library: none of these is the SDK's or another's under another name
    ours = {line.split("\t")[0] for line in lines if line[0] != "#"}
    sdks = {line.split("\t")[0] for line in sdk_library.TABLE.read_text(encoding="utf-8").splitlines() if line[0] != "#"}
    assert not (ours - {"object"}) & (sdks - {"object"})


def test_the_shipped_gax_table_holds_hashes_and_names_only():
    lines = sdk_library.GAX_TABLE.read_text(encoding="utf-8").splitlines()
    # where the names come from, on what terms, and what every body was checked against
    assert "no code" in lines[0] and "GPL-3.0" in lines[0] and "no licence stated" in lines[0]
    assert re.search(r"in at least one of \d+ games with GAX's version text \(\d+ versions\) and in none of \d+ without", lines[0])
    rows = [line.split("\t") for line in lines if line[0] != "#"]
    for digest, size, name, made, fields, library in rows:
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and made in ("c", "asm") and library == "GAX Sound Engine"
        assert re.fullmatch(r"(?:g?GAX|g?Gax|speech_)\w+", name) and not re.search(r"Unknown|_internal\d|sub_", name)
        assert int(size) - (0 if fields == "-" else 4 * len(fields.split(","))) >= 32, name
    assert {"GAX2_new", "GAX_play", "GAX_irq", "GAX_stop"} <= {row[2] for row in rows}
    others = {line.split("\t")[0] for table in (sdk_library.TABLE, sdk_library.THIRD_PARTY_TABLE)
              for line in table.read_text(encoding="utf-8").splitlines()}
    assert len({row[0] for row in rows}) == len(rows) and not {row[0] for row in rows} & others


def test_a_gax_function_is_named_and_set_aside_as_gaxs(tmp_path, monkeypatch):
    net, slug = _game(tmp_path, monkeypatch)
    body = bytes(_rows(net, slug)[OWN]["target"])
    entry, = (e for e, _, _ in tool.entries(_object([("GAX_toy", body, len(body))])))
    table = sdk_library.parse([tool._line((*entry[:3], "c", ()), {"GAX Sound Engine"})])
    monkeypatch.setattr(sdk_library, "_table", lambda: table)
    monkeypatch.setattr(GBA, "sdk_assembly_sizes", (len(body),))
    name_functions(net, slug)
    row = _rows(net, slug)[OWN]
    assert (row["name"], row["status"]) == ("GAX_toy", "asm")
    meta = json.loads(row["meta"])
    assert meta["verified_assembly"]["third_party"] == "GAX Sound Engine"
    assert meta["sdk_display"]["corpora"] == ["GAX Sound Engine (third-party library)"]
    assert "SDK" not in meta["asm_code"] + meta["verified_assembly"]["evidence"] + meta["naming"]["evidence"]
    third_party.refresh(net, net.project_row(slug))
    assert "GAX Sound Engine by Shin'en Multimedia, sound engine (1 of the project's functions is its" in \
        third_party.facts(net.cfg(net.project_row(slug)))


def test_only_a_body_that_gax_games_alone_have_gets_into_the_table(tmp_path, monkeypatch, capsys):
    """A decompilation can be wrong about a function's code, or about whose library it is: the games decide."""
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools"))
    gax = importlib.import_module("gba_gax_signatures")
    ends = {name: FILL + bytes([n, 0x20]) * 4 + bytes.fromhex("7047")
            for n, name in enumerate(("GAX_real", "GAX_wrong", "GAX_elsewhere", "GaxInfoUnknown"))}
    first = list(tool.entries(_object([(name, body, len(body)) for name, body in ends.items()])))
    second = list(tool.entries(_object([("GAX_other_name", ends["GAX_real"], len(ends["GAX_real"]))])))
    games = tmp_path / "games"
    games.mkdir()
    (games / "a.gba").write_bytes(bytes(64) + ends["GAX_real"] + ends["GAX_elsewhere"] + ends["GaxInfoUnknown"] + GAX)
    (games / "b.gba").write_bytes(bytes(32) + ends["GAX_elsewhere"])
    lines = gax.table([("one", first), ("two", second)], [games], 1)
    assert [line.split("\t")[2] for line in lines[2:]] == ["GAX_real"]
    assert "one; two" in lines[0] and "at least one of 1 games" in lines[0] and "none of 1 without" in lines[0]
    said = capsys.readouterr().out
    assert "GAX_wrong" in said and "in no game" in said and "in 1 games without GAX" in said


def test_an_imported_projects_original_is_the_one_its_build_asks_for(tmp_path):
    asked = []

    def net(path):
        fp = SimpleNamespace(root=tmp_path, needs=lambda version: asked.append(version) or {"path": path})
        return SimpleNamespace(cfg=lambda proj: {"version": "us"}, fork_slug=lambda slug: slug,
                               forks=SimpleNamespace(get=lambda slug: (None, fp, None)))
    proj = {"root": str(tmp_path / "other"), "slug": "toy"}
    assert third_party.original_image(net("baserom.gba"), proj) == (tmp_path / "baserom.gba").resolve()
    assert asked == ["us"]
    for path in (None, "", "../outside.gba"):  # none asked for, or a project naming a file that isn't in it
        assert third_party.original_image(net(path), proj) is None
