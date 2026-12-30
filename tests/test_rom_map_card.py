"""The README's ROM map (app/rom_map_card.py): the Overview tab's squares, drawn from the saved scan."""

import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from decompnet.app import repository_progress, rom_explorer, rom_map_card, save_readme

JS = Path(rom_map_card.__file__).parent / "static" / "js"


def _region(start, size, kind, symbols=()):
    return {"id": f"r{start:x}", "start": start, "end": start + size, "size": size, "kind": kind, "functions": [],
            "symbols": list(symbols), "mappings": [{"segment": "main", "address": 0x80000000 + start}]}


def _report():
    table = {"name": "gSecretTable", "segment": "main", "address": 0x80000100, "size": 0x200}
    return {"size": 0x1000, "image_hash": "h", "regions": [
        _region(0, 0x40, "rom header"), _region(0x40, 0xC0, "code"),
        _region(0x100, 0x100, "image", [table]), _region(0x200, 0x100, "image"),  # (one asset in two display pages)
        _region(0x300, 0x100, "animation"), _region(0x400, 0x100, "a kind the page doesn't know"),
        _region(0x500, 0xB00, "unknown")]}


def test_types_and_colours_are_the_pages():
    source = (JS / "rom-explorer.js").read_text(encoding="utf-8")
    listed = re.search(r"const ROM_TYPES=(\[\[.*?\]\]);", source, re.S)[1]
    assert [list(row) for row in rom_map_card.TYPES] == json.loads(listed.replace("'", '"'))
    assert all(color in rom_map_card.COLORS for color in re.findall(r"--rom-color-\w+", source))


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_squares_are_the_ones_the_overview_draws():
    """Run the page's own functions on the same report: same squares in the same order, same colours, same columns."""
    report, annotations = _report(), {"r500": {"kind": "audio", "name": "mine"}}
    page = {**report, "regions": [{**r, "annotation": annotations.get(r["id"], {})} for r in report["regions"]]}
    page["asset_groups"] = rom_map_card.groups(page)
    explorer = (JS / "rom-explorer.js").read_text(encoding="utf-8")
    discovery = (JS / "rom-discovery.js").read_text(encoding="utf-8")
    layout = (JS / "map.js").read_text(encoding="utf-8")

    def function(source, name):
        return re.search(rf"^function {name}\(.*?^}}", source, re.S | re.M)[0]

    script = "\n".join([re.search(r"const ROM_TYPES=.*?;\n", explorer)[0],
                        re.search(r"const ROM_COLORS=.*?;", explorer, re.S)[0],
                        function(explorer, "romMapTypes"), function(explorer, "romRegionType"),
                        function(discovery, "romTypeRows"), function(layout, "squareMapLayout"),
                        f"const rows=romTypeRows({{report:{json.dumps(page)}}});"
                        "console.log(JSON.stringify([rows.map(r=>romRegionType(r)[0]),[...romMapTypes(rows)],"
                        "[1,50,900,9000].map(n=>squareMapLayout(848,n))]))"])
    kinds, types, layouts = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True,
                                                      check=True, timeout=60).stdout)
    assert rom_map_card._kinds(report, annotations) == kinds == ["rom header", "code", "image", "animation", "other", "audio"]
    assert rom_map_card._types(kinds) == {key: (t["label"], t["count"], rom_map_card.COLORS[t["color"]])
                                          for key, t in types}
    assert [rom_map_card._layout(848, n) for n in (1, 50, 900, 9000)] == [(v["size"], v["gap"], v["cols"]) for v in layouts]


def test_the_picture_says_types_and_counts_and_nothing_of_the_game():
    svg = rom_map_card.draw(_report(), {}, "A <Game>", "scan 1")
    ET.fromstring(svg)
    assert svg.count("M") >= 6 and "Image (1)" in svg and "Unknown (1)" in svg
    assert "gSecretTable" not in svg and "80000100" not in svg and "A &lt;Game&gt;" in svg


class _Net:
    def __init__(self, state):
        self.state, self.reads = state, 0

    def project_store(self, _):
        return self

    def one(self, _, key):
        assert key == rom_explorer.PREFIX + "7"
        return {"value": json.dumps(self.state)} if self.state else None

    def cfg(self, _):
        return {}


def test_it_is_drawn_again_only_when_the_scan_changes(tmp_path, monkeypatch):
    net, proj = _Net(None), {"id": 7, "slug": "g", "name": "G"}
    assert not rom_map_card.refresh(net, proj, tmp_path) and not (tmp_path / rom_map_card.CARD).exists()
    net.state = {"report": _report(), "annotations": {}}
    read = rom_explorer._read
    monkeypatch.setattr(rom_explorer, "_read", lambda *a: setattr(net, "reads", net.reads + 1) or read(*a))
    assert rom_map_card.refresh(net, proj, tmp_path) and rom_map_card.refresh(net, proj, tmp_path)
    assert net.reads == 1
    first = (tmp_path / rom_map_card.CARD).read_text()
    net.state["annotations"] = {"r500": {"kind": "audio"}}
    assert rom_map_card.refresh(net, proj, tmp_path)
    assert net.reads == 2 and (tmp_path / rom_map_card.CARD).read_text() != first
    net.state = None  # another computer's picture stays where the game was never scanned
    assert rom_map_card.refresh(net, proj, tmp_path)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_a_finished_game_gets_it_at_its_next_checkpoint(tmp_path, newline):
    """A scan changes no count, so no save follows it: a checkpoint adds the picture to both READMEs."""
    net, proj = _Net({"report": _report(), "annotations": {}}), {"id": 7, "slug": "g", "name": "G"}
    folder = tmp_path / "progress"
    folder.mkdir()
    (tmp_path / "build.json").write_text("{}")
    for path, prefix in ((folder / "README.md", ""), (tmp_path / "README.md", "progress/")):
        shown = f"![a]({prefix}{save_readme.CARD})\n\n![b]({prefix}{save_readme.GRID_CARD})\n\nGreen: matched."
        path.write_bytes(("# G\n\n" + save_readme.block("visuals", shown) + "\n\nMine.\n").replace("\n", newline).encode())
    save_readme.refresh_map(net, proj, folder)
    save_readme.refresh_map(net, proj, folder)
    for path, link in ((folder / "README.md", rom_map_card.CARD), (tmp_path / "README.md", "progress/" + rom_map_card.CARD)):
        text = path.read_bytes().decode()
        assert text.count(f"]({link})") == 1 and text.endswith(f"Mine.{newline}")
        assert text.index(save_readme.GRID_CARD) < text.index(link) < text.index("Green")
        assert newline == "\n" or "\n" not in text.replace("\r\n", "")
    manifest = {"functions": {}, "headers": {}}
    assert rom_map_card.CARD in repository_progress.owned(manifest, folder)
    assert rom_map_card.CARD not in repository_progress.owned(manifest)


def test_an_unreadable_scan_does_not_stop_a_save(tmp_path):
    save_readme._rom_map(_Net({"report": {"regions": [{}]}, "annotations": {}}), {"id": 7, "slug": "g"}, tmp_path, "G")
    assert not (tmp_path / rom_map_card.CARD).exists()
