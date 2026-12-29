"""The GBA native port as a Mac app holds the program and SDL, never the ROM."""
import random

import pytest

from decompnet.consoles.gba.native import export, pictures
from decompnet.consoles.gba.native.pipeline import BuildError

ROM = random.Random(7).randbytes(4096)


def _built(tmp_path, program=b"a program"):
    out, sdl = tmp_path / "build", tmp_path / "sdl"
    out.mkdir(), sdl.mkdir()
    for path, data in ((out / "game-window", program), (out / "start.bin", b"\2" * 16), (out / "mGBA-LICENSE.txt", b"MPL"),
                       (sdl / "libSDL3.0.dylib", b"sdl")):
        path.write_bytes(data)
    return out, sdl


def test_the_app_holds_what_it_runs_on_and_asks_for_the_rom(tmp_path):
    out, sdl = _built(tmp_path)
    app = export.package(tmp_path / "dest", out, title="A Game", sha1="ab" * 20, image=ROM, sdl=sdl, platform="test")
    assert [p.name for p in (app / "Contents" / "MacOS").iterdir()] == ["play"]
    assert {"game", "libSDL3.0.dylib", "start.bin"} <= {p.name for p in (app / "Contents" / "Resources").iterdir()}
    script = (app / "Contents" / "Resources" / "play.sh").read_text(encoding="utf-8")
    assert "ab" * 20 in script and "choose file" in script
    assert "Keep this app to yourself" in (app.parent / "README.txt").read_text(encoding="utf-8")


def test_a_program_holding_the_roms_bytes_is_not_exported(tmp_path):
    out, sdl = _built(tmp_path, b"x" * 100 + ROM[1000:1200])
    with pytest.raises(BuildError, match="bytes of the ROM"):
        export.package(tmp_path / "dest", out, title="A Game", sha1="ab" * 20, image=ROM, sdl=sdl, platform="test")
    assert not (tmp_path / "dest").exists()


def test_a_port_that_is_not_linked_says_so(tmp_path):
    with pytest.raises(BuildError, match="Compile for PC"):
        export.package(tmp_path / "dest", tmp_path, title="A Game", sha1="ab" * 20, image=ROM, sdl=tmp_path, platform="test")


def test_only_the_checks_own_pictures_are_served(tmp_path):
    pictures.folder(tmp_path).mkdir()
    (pictures.folder(tmp_path) / "frame000200.png").write_bytes(b"png")
    assert pictures.image(tmp_path, "frame000200.png")
    assert pictures.image(tmp_path, "../frame000200.png").parent == pictures.folder(tmp_path)
    assert pictures.image(tmp_path, "pictures.json") is None
    assert pictures.load(tmp_path) is None
