"""The N64's half of Check state and Check sound (consoles/n64/accuracy.py), with the emulator and the port stood in for:
the two sides' files go through the app's jobs to a result."""

from __future__ import annotations

import contextlib
import struct
from array import array

from decompnet import consoles
from decompnet.app import sound_check, state_check
from decompnet.port import sound_compare as sc

quiet = lambda *a: None  # noqa: E731


def _net(tmp_path, monkeypatch, run_both):
    import decompnet.app.analysis_image as analysis_image
    from decompnet.port import frame_compare
    from decompnet.port.wasm import build, play

    console = type("Console", (), {"name": "N64", "emulator": type("E", (), {"installed": staticmethod(lambda: tmp_path),
                                                              "ensure": staticmethod(lambda log: tmp_path)}),
                                   "emulator_checks": frozenset(("state", "sound")),
                                   "accuracy": consoles.get("n64").accuracy})
    net = type("Net", (), {"progress": type("P", (), {"view": lambda self: contextlib.nullcontext()})(),
                           "project_row": lambda self, slug: {"root": str(tmp_path), "id": 1},
                           "console": lambda self, proj: console, "is_rom": lambda self, proj: True})()
    monkeypatch.setattr(play, "game", lambda net, slug: (tmp_path / "repo", {}, tmp_path / "rom.z64"))
    monkeypatch.setattr(play, "inputs", lambda net, slug, log: {})
    monkeypatch.setattr(analysis_image, "original_path", lambda proj, cfg: tmp_path / "orig.z64")
    monkeypatch.setattr(build, "build", lambda *a, **kw: tmp_path / "program")
    monkeypatch.setattr(frame_compare, "run_both", run_both)
    monkeypatch.setattr(frame_compare, "retraces_per_second", lambda rom: 60)
    return net


def test_state_reads_both_sides_ram_and_names_the_first_difference(tmp_path, monkeypatch):
    def run_both(program, rom, points, inputs, work, **kw):
        work.mkdir(parents=True, exist_ok=True)
        sides = []
        for side, value in (("console", 5), ("port", 6)):
            files = {}
            for n in points:
                files[n] = work / f"{side}{n}"
                files[n].write_bytes(struct.pack(">I", value))
            sides.append(files)
        return None, *sides

    net = _net(tmp_path, monkeypatch, run_both)
    monkeypatch.setattr(state_check, "resolver", lambda net, proj: (lambda name: None, lambda address: None))
    monkeypatch.setattr(state_check, "symbol_descriptions", lambda net, pid: state_check.SymbolDescriptions())
    got = state_check.check(net, "game", 900, "", "n 0x80000000 4", log=quiet)
    assert got["differences"] == got["frames"] > 0 and got["located"] is None
    assert got["sentence"] == "Frame 600: n.+0x0 (0x80000000) is 5 on the console and 6 in the port"
    assert not (state_check.folder(tmp_path) / "work").exists()


def test_sound_compares_the_two_logs(tmp_path, monkeypatch):
    def run_both(program, rom, points, inputs, work, *, sound, **kw):
        for path, loud in zip(sound, (8000, 1000)):
            sc.write_log(path, [sc.Buffer(n, 32000, array("h", [loud, loud, -loud, -loud] * 267)) for n in range(120)])

    net = _net(tmp_path, monkeypatch, run_both)
    got = sound_check.check(net, "game", 900, "", log=quiet)
    assert got["first"]["kind"] == "loudness" and got["sentence"].endswith("in the port).") and got["located"] is None
    assert got["list"][0]["clip"] is not None
