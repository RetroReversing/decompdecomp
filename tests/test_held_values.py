"""Hardware values: words the reversing emulator holds in every run of a project's game (held_values.py)."""
import json
import shutil
import struct
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import held_values
from decompnet.app import hardware_values
from decompnet.consoles.gba import cartridge_hardware
from decompnet.consoles.gba import emulator as mgba
from decompnet.consoles.n64 import emulator as mupenre
from decompnet.network import NetworkError
from tests.test_function_trace import game  # noqa: F401 - a fixture: a project with a stand-in emulator

SWITCH = {0x09FE01C0: 0x6000}


def _cartridge(path: Path, *, recognised: bool = True) -> Path:
    """A made-up image with what tells an Action Replay MAX: two register addresses and its notice."""
    data = bytearray(0x400)
    if recognised:
        data[0x100:0x108] = struct.pack("<II", cartridge_hardware.SWITCH, cartridge_hardware.REVISION)
        data[0x200:0x200 + len(cartridge_hardware.NOTICE)] = cartridge_hardware.NOTICE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_a_recognised_cartridge_gets_its_values_and_other_games_none(tmp_path):
    assert held_values.for_run(_cartridge(tmp_path / "a" / "rom.gba"), mgba) == SWITCH
    assert held_values.for_run(_cartridge(tmp_path / "b" / "rom.gba", recognised=False), mgba) == {}
    assert held_values.for_run(_cartridge(tmp_path / "c" / "rom.z64"), mupenre) == {}  # the N64 recognises none yet


def test_the_users_values_win_an_empty_list_included_and_reach_images_built_inside_the_project(tmp_path):
    _cartridge(tmp_path / "rom.gba")
    shifted = _cartridge(tmp_path / "build" / "shiftability" / "work" / "shifted.gba")
    held_values.save(tmp_path, held_values.parse([{"address": "02000010", "value": "0x5", "note": " a  note "}], mgba.HELD_RANGES))
    assert json.loads((tmp_path / held_values.FILE).read_text())["values"] == [
        {"address": "0x02000010", "value": "0x00000005", "note": "a note"}]
    assert held_values.for_run(tmp_path / "rom.gba", mgba) == held_values.for_run(shifted, mgba) == {0x02000010: 5}
    held_values.save(tmp_path, [])
    assert held_values.for_run(tmp_path / "rom.gba", mgba) == {}
    held_values.forget(tmp_path)
    assert held_values.for_run(shifted, mgba) == SWITCH


@pytest.mark.parametrize("entry, said", [
    ({"address": "0x02000002", "value": "1"}, "multiple of 4"),
    ({"address": "0x04000130", "value": "1"}, "can't be held"),  # the console's own registers aren't memory
    ({"address": "gPlayer", "value": "1"}, "hex number"),
    ({"address": "0x02000000", "value": "0x123456789"}, "hex number"),
    ({"address": "0x02000000"}, "hex number"),
    ("0x02000000", "needs an address"),
])
def test_a_value_that_cannot_be_held_says_what_to_fix(entry, said):
    with pytest.raises(NetworkError, match=said):
        held_values.parse([entry], mgba.HELD_RANGES)
    with pytest.raises(NetworkError, match="listed twice"):
        held_values.parse([{"address": "2000000", "value": "1"}] * 2, mgba.HELD_RANGES)


@pytest.mark.parametrize("emulator, name", [(mgba, "rom.gba"), (mupenre, "rom.z64")])
def test_every_run_holds_them_and_its_own_patches_win(tmp_path, monkeypatch, emulator, name):
    rom = _cartridge(tmp_path / name, recognised=False)
    first, second = (start + 0x10 for start, _, _ in (emulator.HELD_RANGES[0],) * 2)
    second += 4
    held_values.save(tmp_path, held_values.parse(
        [{"address": f"{first:X}", "value": "1"}, {"address": f"{second:X}", "value": "2"}], emulator.HELD_RANGES))
    seen = {}

    class Started(Exception):
        pass

    def popen(argv, env, **_):
        seen.update(env)
        raise Started
    monkeypatch.setattr(emulator, "installed", lambda: tmp_path)
    monkeypatch.setattr(emulator, "current", lambda folder, *a: folder)
    monkeypatch.setattr(emulator.subprocess, "Popen", popen)
    with pytest.raises(Started):
        emulator.run(rom, 10, patches={second: 3})
    assert seen["EMU_PATCH"] == f"{first:X}:1,{second:X}:3"


def test_the_page_reads_saves_and_resets_them(tmp_path):
    _cartridge(tmp_path / "rom.gba")
    proj = {"root": str(tmp_path)}
    net = SimpleNamespace(project_row=lambda slug, sync=True: proj, is_rom=lambda p: True, cfg=lambda p: {"rom": {"file": "rom.gba"}},
                          console=lambda p: SimpleNamespace(emulator=mgba))
    start = hardware_values.view(net, "game")
    assert start["source"] == "automatic" and held_values.words(start["values"]) == SWITCH
    mine = hardware_values.change(net, "game", {"values": []})
    assert mine["source"] == "yours" and mine["values"] == [] and mine["automatic"] == start["values"]
    with pytest.raises(NetworkError):
        hardware_values.change(net, "game", {"values": "nonsense"})
    assert hardware_values.change(net, "game", {"reset": True}) == start
    net.console = lambda p: SimpleNamespace(emulator=None)
    assert hardware_values.view(net, "game") == {"available": False}


def test_a_reimport_carries_them_to_its_new_folder(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(), new.mkdir()
    held_values.carry(old, new)
    assert not list(new.iterdir())
    held_values.save(old, [])
    held_values.carry(old, new)
    assert held_values.saved(new, mgba.HELD_RANGES) == []


def test_a_damaged_file_is_reported_not_ignored(tmp_path):
    rom = _cartridge(tmp_path / "rom.gba")
    (tmp_path / held_values.FILE).write_text("{")
    with pytest.raises(NetworkError, match="save the hardware values again"):
        held_values.for_run(rom, mgba)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_panel_saves_once_keeps_typed_lines_and_shows_errors():
    done = subprocess.run(["node", str(Path(__file__).parent / "gui_hardware_values.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr


def test_the_route_serves_saves_and_refuses_with_a_reason(game, tmp_path):  # noqa: F811
    from starlette.testclient import TestClient

    from decompnet.app import window
    from decompnet.app.server import build
    net, fake = game
    fake.HELD_RANGES = mupenre.HELD_RANGES
    mcp, manager, security, _ = build(net, tmp_path / "api", 6498, "held-test")
    client = TestClient(mcp.streamable_http_app(transport_security=security, host="127.0.0.1"),
                        base_url="http://127.0.0.1:6498", headers={"User-Agent": window.TOKEN_AGENT + "held-test"})

    def post(**body):
        return client.post("/api/hardware-values", headers={"X-Decomp": "1"}, json={"slug": "game", **body})
    try:
        assert client.get("/api/hardware-values?slug=game").json()["source"] == "none"
        assert post(values=[{"address": "80000010", "value": "1"}]).json()["values"][0]["address"] == "0x80000010"
        bad = post(values=[{"address": "80000011", "value": "1"}])
        assert bad.status_code == 400 and "multiple of 4" in bad.json()["error"]
        assert client.get("/api/hardware-values?slug=game").json()["source"] == "yours"
        assert post(reset=True).json()["source"] == "none"
    finally:
        manager.shutdown()
