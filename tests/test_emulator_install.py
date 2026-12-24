"""The reversing emulators install themselves: setup, every import and reimport, and whatever a user starts that runs
the game. A GBA player had to find mGBA under Compilers & tools first. Nothing here builds anything."""
import contextlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import consoles, toolchains
from decompnet.app import (
    accuracy,
    analysis_image,
    behaviour,
    call_hints,
    cli,
    function_trace,
    mcp_gateway,
    shiftability_check,
)
from decompnet.app.engine import RomNetwork
from decompnet.consoles.gba import GBA, header
from decompnet.consoles.gba import emulator as mgba
from decompnet.consoles.gba import split as gba_split
from decompnet.consoles.n64 import emulator as mupen
from decompnet.rom.split import Segment, SplitResult


def test_setup_installs_both_reversing_emulators(monkeypatch):
    asked = []
    monkeypatch.setattr(toolchains, "install", lambda tid, log=print, **_: asked.append(tid))
    monkeypatch.setattr(toolchains, "fetch_missing_sources", lambda **_: None)
    monkeypatch.setattr(mcp_gateway, "install", lambda **_: None)
    monkeypatch.setattr(cli, "use_own_wine_prefix", lambda: None)
    monkeypatch.setattr(cli.window, "missing", lambda: None)
    assert cli.setup(None) == 0
    for tid in ("mupenre", "mgba"):
        assert tid in asked or not toolchains.get(tid).supported


def _gba_game(tmp_path, monkeypatch, events) -> Path:
    """A homemade cartridge header and a stand-in split, so an import needs none of the console's tools."""
    rom = bytearray(0x200)
    rom[0:4] = bytes.fromhex("2e0000ea")  # b 0x080000C0
    rom[header.FIXED_START] = 0x96
    rom[header.CHECKSUM] = header.checksum(rom)
    rom[0xC0:0xC4] = bytes.fromhex("00b500bd")
    game = tmp_path / "game.gba"
    game.write_bytes(rom)
    real = gba_split.GbaFunction("real", header.BASE + 0xC0, 0xC0, bytes(rom[0xC0:0xC4]),
                                 "\tthumb_func_start real\n", 2, True, [], False, "rom")

    def split_game(self, workdir, picked, **_):
        events.append("split")
        return SplitResult([real], [], [Segment("rom", 0, len(rom), header.BASE)], {}, workdir / "functions.cfg",
                           "", "", "gba", 0, "")
    monkeypatch.setattr(type(GBA), "split_game", split_game)
    return game


@pytest.mark.skipif(not toolchains.get("mgba").supported, reason="mGBA has no build for this computer")
def test_an_import_and_a_reimport_build_the_emulator_and_go_on_when_that_fails(tmp_path, monkeypatch):
    events, said = [], []
    game = _gba_game(tmp_path, monkeypatch, events)
    monkeypatch.setenv("DECOMP_AUTO_TOOLS", "on")
    monkeypatch.delenv("DECOMP_EMULATOR", raising=False)
    monkeypatch.setattr(mgba, "installed", lambda: None)
    monkeypatch.setitem(mgba._auto, "failed", 0.0)

    def no_compiler(tid, log=print):
        events.append(f"build {tid}")
        raise toolchains.ToolchainError("it needs a C compiler")
    monkeypatch.setattr(toolchains, "ensure", no_compiler)
    net = RomNetwork(tmp_path / "app.db", tmp_path / "home")
    slug = net.import_rom(game, confirmed=True, log=said.append)
    assert events == ["build mgba", "split"]
    assert any("could not be built" in line and "C compiler" in line for line in said), said

    events.clear()
    monkeypatch.setitem(mgba._auto, "failed", 0.0)  # (an hour later)
    assert net.reimport_rom(slug, game, confirmed=True, log=said.append)["functions"] == 1
    assert events == ["build mgba", "split"]


@pytest.mark.parametrize("emulator", [mgba, mupen], ids=["gba", "n64"])
def test_a_run_builds_a_missing_emulator_before_refusing(emulator, tmp_path, monkeypatch):
    built = []
    monkeypatch.setattr(emulator, "installed", lambda: None)
    monkeypatch.setattr(emulator, "ensure", lambda log=print: built.append(True))
    with pytest.raises(emulator.EmulatorError, match="isn't installed"):
        emulator.run(tmp_path / "game", 60)
    assert built


@pytest.mark.parametrize("emulator", [mgba, mupen], ids=["gba", "n64"])
def test_switching_the_emulator_off_builds_nothing(emulator, monkeypatch):
    monkeypatch.setenv("DECOMP_AUTO_TOOLS", "on")
    monkeypatch.setenv("DECOMP_EMULATOR", "0")
    monkeypatch.setitem(emulator._auto, "failed", 0.0)
    monkeypatch.setattr(emulator, "installed", lambda: None)
    monkeypatch.setattr(toolchains, "ensure", lambda *a, **k: pytest.fail("built"))
    assert emulator.ensure() is None


class Built(Exception):
    pass


def _build(log=print):
    raise Built(log)


@pytest.mark.parametrize("started", ["check", "shiftability", "trace", "call hints", "behaviour"])
def test_a_job_builds_the_emulator_into_its_own_log(started, tmp_path, monkeypatch):
    """What a user starts builds the emulator before it asks whether it is there, telling the job's log."""
    console = SimpleNamespace(
        name="Game Boy Advance", emulator=SimpleNamespace(ensure=_build), features=GBA.features,
        emulator_checks=GBA.emulator_checks, accuracy=GBA.accuracy, shiftability=GBA.shiftability)
    proj = {"id": 1, "root": str(tmp_path), "slug": "game", "config": "{}"}
    store = SimpleNamespace(one=lambda *a: {"name": "f", "vram": 0x080000C0, "status": "matched"},
                            all=lambda *a: [{"vram": 0x080000C0}])
    net = SimpleNamespace(progress=SimpleNamespace(view=contextlib.nullcontext), is_rom=lambda p: True,
                          project_row=lambda slug: proj, console=lambda p: console, cfg=lambda p: {},
                          project_store=lambda pid: store)
    rom = tmp_path / "game.gba"
    rom.write_bytes(b"rom")
    monkeypatch.setattr(analysis_image, "original_path", lambda *a: rom)
    monkeypatch.setattr(function_trace, "_project", lambda *a: (proj, console))
    monkeypatch.setattr(call_hints, "_check", lambda *a: (proj, console))
    monkeypatch.setattr(behaviour, "_project", lambda *a: (proj, console, None))
    console.behaviour = SimpleNamespace(UNIT="VIs")
    said = [].append
    with pytest.raises(Built) as built:
        if started == "check":
            accuracy.part(net, proj, console, "state", "state", said)
        elif started == "shiftability":
            shiftability_check.check(net, "game", log=said)
        elif started == "trace":
            function_trace.run_trace(net, "game", log=said)
        elif started == "call hints":
            call_hints.record(net, "game", "f", log=said)
        else:
            behaviour.compare(net, "game", "f", log=said)
    assert built.value.args[0] is said


def test_asking_why_a_check_is_unavailable_builds_nothing(monkeypatch):
    monkeypatch.setattr(mgba, "installed", lambda: None)
    monkeypatch.setattr(mgba, "ensure", _build)
    for console in (consoles.get("gba"),):
        assert "isn't installed" in console.accuracy.missing(console)
        assert "isn't installed" in console.shiftability.missing(console)
