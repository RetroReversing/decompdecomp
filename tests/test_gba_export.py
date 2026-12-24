"""The GBA matched build's exports and options (consoles/gba/matched/export.py, options.py): what goes in, that no byte of
the ROM does, the launcher's ROM check and saves; and, where the tools are installed (CI has none), a real export of the
homemade game (projects/demo-gba-play)."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from decompnet import toolchains
from decompnet.app import window
from decompnet.app.server import build as build_app
from decompnet.consoles.gba import matched
from decompnet.consoles.gba.matched import export, options
from decompnet.network import NetworkError
from decompnet.port.readiness import readiness
from tests.test_gba_matched import demo_builder, make_project, needs_tools, quiet

# a ROM-like block of bytes: every run of it is distinct
ROM = b"".join(hashlib.sha256(n.to_bytes(4, "little")).digest() for n in range(1024))
SHA1, SHA256 = hashlib.sha1(ROM).hexdigest(), hashlib.sha256(ROM).hexdigest()


def stand_in(tmp_path: Path):
    """A pretend gba-recomp release, its program and a library, none holding the ROM."""
    release = tmp_path / "release"
    release.mkdir()
    for name in ("LICENSE-MIT", "LICENSE-APACHE", "THIRD-PARTY.md", "README-CLI.txt"):
        (release / name).write_text(name)
    program = release / "recomp"
    # (writes what it was given, and a save beside the ROM as gba-recomp does)
    program.write_text("#!/bin/sh\n# /home/x/.cargo/registry/src/index.crates.io-1/winit-0.30.13/src/lib.rs\n"
                       'rom="$2"; { echo "$@"; echo "$HOME"; echo "$RECOMP_EWRAM"; echo "$DECOMP_GBA_ORIGINAL"; echo "[$RECOMP_RECORD_INPUT]"; } > "$HOME/../ran"\n'
                       'echo saved > "${rom%.gba}.sav"\n')
    program.chmod(0o755)
    library = tmp_path / "matched.dylib"
    library.write_bytes(b"library of compiled C" * 50)
    return release, program, library


def pack(tmp_path, kind, platform, **how):
    release, program, library = stand_in(tmp_path)
    dest = tmp_path / kind
    path = export.package(dest, kind, title="A Game: $(boom) `x` \"q\"", sha1=SHA1, sha256=SHA256, library=library,
                          program=program, release=release, chosen=how.pop("chosen", None), platform=platform, **how)
    return dest, path


def files(folder: Path):
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink())


def test_the_options_are_gba_recomps_files():
    assert options.normalize(None)["device"] == "gamepad"
    cfg = options.input_cfg({"key_a": "Space", "pad_a": "South", "stick_deadzone": "0.25", "nonsense": 1})
    assert "key.a = Space\n" in cfg and "pad.a = South\n" in cfg and "device = gamepad\n" in cfg
    assert "stick_deadzone = 0.25\n" in cfg and "nonsense" not in cfg
    assert options.av_cfg({"screen": "raw", "vsync": "true"}).splitlines()[:2] == ["audio.enhanced = false", "video.screen = raw"]
    with pytest.raises(NetworkError, match="Button A: key: choose"):
        options.normalize({"key_a": "F11"})
    # nothing gba-recomp has no setting for
    assert not {"fps60", "scale", "fullscreen", "rumble", "fast_forward"} & set(options.BY_KEY)


def test_a_stretch_of_the_rom_is_found_wherever_it_lies_and_fills_are_not(tmp_path):
    planted = tmp_path / "file"
    planted.write_bytes(b"x" * 101 + ROM[5000:5060] + b"y" * 7)
    assert export.rom_bytes_in(planted, ROM) is not None
    planted.write_bytes(bytes(4096) + b"\xff" * 4096)
    assert export.rom_bytes_in(planted, bytes(8192) + ROM) is None


@pytest.mark.parametrize("kind, platform, launcher", [("window", "darwin", "play"), ("app", "linux", "play.sh"),
                                                      ("app", "win32", "play.bat")])
def test_an_export_holds_the_player_the_library_and_licences_and_no_rom(tmp_path, kind, platform, launcher):
    if platform != sys.platform and kind == "window":
        pytest.skip("the launcher is compiled and signed on a Mac; checked there")
    dest, path = pack(tmp_path, kind, platform)
    names = {p.name for p in files(dest)}
    assert {"matched.dylib", "input.cfg", "av.cfg", "gba-recomp-LICENSE-MIT", "gba-recomp-LICENSE-APACHE",
            "gba-recomp-THIRD-PARTY.md", "WABT.txt", "gba-recomp-rust-crates.txt"} <= names
    assert any(n in names for n in ("recomp", "recomp.exe"))
    assert not any(n.endswith((".gba", ".sav")) for n in names)
    assert "winit-0.30.13" in next(p for p in files(dest) if p.name.startswith("gba-recomp-rust")).read_text()
    for p in files(dest):
        assert export.rom_bytes_in(p, ROM, run=16, step=1) is None, p
    scripts = "".join(p.read_text(errors="replace") for p in files(dest) if p.name in ("play.sh", "play.bat"))
    assert SHA1 in scripts and f"{SHA256}-e" in scripts and "--no-bios" in scripts
    assert "$(boom" not in scripts and "`x`" not in scripts, "a title can't put commands into the launcher"


def test_a_mac_app_is_refused_elsewhere(tmp_path):
    with pytest.raises(NetworkError, match="made on a Mac"):
        pack(tmp_path, "window", "linux")


@pytest.mark.skipif(os.name == "nt", reason="the launcher is a shell script")
def test_the_launcher_wants_the_right_rom_and_keeps_saves_apart(tmp_path):
    dest, path = pack(tmp_path, "app", sys.platform, chosen={"screen": "raw"}, original=[0x08000101, 0x08000000])
    home = tmp_path / "player"
    home.mkdir()
    mine = tmp_path / "mine.gba"
    mine.write_bytes(ROM)
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "RECOMP_RECORD_INPUT": "/nowhere"}
    other = tmp_path / "other.gba"
    other.write_bytes(ROM[::-1])
    done = subprocess.run(["sh", str(path), str(other)], env=env, capture_output=True, text=True)
    assert done.returncode == 1 and SHA1 in done.stdout and not list(home.rglob("*.sav"))
    assert subprocess.run(["sh", str(path)], env=env, capture_output=True).returncode == 2, "no ROM yet"
    done = subprocess.run(["sh", str(path), str(mine)], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    [save] = list(home.rglob("game.sav"))
    assert not (tmp_path / "mine.sav").exists(), "the save is the export's own, not beside the player's ROM"
    support = save.parent
    args, private, ewram, off, record = (support / "ran").read_text().splitlines()
    assert record == "[]", "a player's gba-recomp variables don't reach the game"
    assert args.startswith("play ") and args.endswith("--status --no-bios") and ewram == "1"
    assert private == str(support / "home") and off == "08000000,08000101"
    av = next((support / "home").rglob("av.cfg"))
    assert "video.screen = raw" in av.read_text()
    av.write_text("video.screen = classic\n")  # the player, in the game's menu
    assert subprocess.run(["sh", str(path)], env=env, capture_output=True).returncode == 0, "the ROM is remembered"
    assert "classic" in av.read_text(), "and their change stays"
    assert next((support / "home").rglob(f"{SHA256}-e.dylib")).read_bytes() == (dest / "matched.dylib").read_bytes()


@pytest.mark.skipif(sys.platform != "darwin", reason="the Mac app's script uses the Mac's dialogs and shasum")
def test_the_mac_app_asks_again_until_the_rom_is_the_right_one(tmp_path):
    release, program, library = stand_in(tmp_path)
    dest = tmp_path / "window"
    export.package(dest, "window", title="Game", sha1=SHA1, sha256=SHA256, library=library, program=program,
                   release=release, chosen=None)
    mine, other = tmp_path / "mine.gba", tmp_path / "other.gba"
    mine.write_bytes(ROM)
    other.write_bytes(ROM[::-1])
    tools = tmp_path / "bin"
    tools.mkdir()
    # a pretend osascript: the file dialog gives the wrong ROM, then the right one; alerts are noted
    (tools / "osascript").write_text(f'#!/bin/sh\ncase "$2" in *"choose file"*) n=$(cat {tmp_path}/n 2>/dev/null || echo 0); '
                                     f'echo $((n+1)) > {tmp_path}/n; [ $n = 0 ] && echo {other} || echo {mine};; '
                                     f'*) echo "$2" >> {tmp_path}/alerts;; esac\n')
    (tools / "osascript").chmod(0o755)
    home = tmp_path / "player"
    home.mkdir()
    env = {"HOME": str(home), "PATH": f"{tools}:{os.environ['PATH']}"}
    script = next(dest.glob("*.app")) / "Contents" / "Resources" / "play.sh"
    done = subprocess.run(["/bin/bash", str(script)], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "not the ROM this game needs" in (tmp_path / "alerts").read_text() and (tmp_path / "n").read_text().strip() == "2"
    support = home / "Library" / "Application Support" / "com.decompdecomp.port.game"
    assert (support / "rom-path").read_text() == str(mine) and (support / "game.sav").is_file()


def test_play_keeps_its_save_apart_from_the_rom_only_mode(tmp_path):
    rom = tmp_path / "rom.gba"
    rom.write_bytes(ROM)
    (tmp_path / "rom.sav").write_bytes(b"rom-only progress")
    out = tmp_path / "build"
    link = matched.play_rom(rom, out)
    assert link.read_bytes() == ROM and link.with_suffix(".sav").read_bytes() == b"rom-only progress"
    link.with_suffix(".sav").write_bytes(b"matched progress")
    (tmp_path / "rom.sav").write_bytes(b"later rom-only progress")
    matched.play_rom(rom, out)
    assert link.with_suffix(".sav").read_bytes() == b"matched progress"
    assert (tmp_path / "rom.sav").read_bytes() == b"later rom-only progress"


def test_the_porting_tab_offers_the_gbas_own_exports_and_options(tmp_path):
    rows = [{"name": "one", "vram": 0x08000000, "size": 4, "thumb": True, "c": "int one(void) { return 1; }"}]
    net, root = make_project(tmp_path, bytes(64), rows, {}, "typedef int s32;")
    with net.progress.view():
        runtime = readiness(net, "game")["build_modes"][1]["runtimes"][0]
    assert runtime["exportable"]
    (tmp_path / ".decomp").mkdir()
    mcp, _, security, _ = build_app(net, tmp_path / ".decomp", 6498, "secret")
    client = TestClient(mcp.streamable_http_app(transport_security=security, host="127.0.0.1"), base_url="http://127.0.0.1:6498",
                        headers={"User-Agent": f"Mozilla/5.0 {window.TOKEN_AGENT}secret", "X-Decomp": "1"})
    found = client.get("/api/port-export-options?slug=game").json()
    assert [c["id"] for c in found["choices"]] == ["window", "app"] and "Your matched C" in found["hint"]
    assert client.post("/api/port-export-options", json={"slug": "game", "targets": ["app"]}).json() == {"targets": ["app"]}
    assert "error" in client.post("/api/port-export-options", json={"slug": "game", "targets": ["web"]}).json()
    reply = client.get("/api/port-options?slug=game").json()
    assert reply["rows"][0]["key"] == "screen" and reply["options"]["screen"] == "frontlit" and "gba-recomp" in reply["intro"]
    saved = client.post("/api/port-options", json={"slug": "game", "options": {"screen": "raw"}}).json()
    assert saved["options"]["screen"] == "raw" and options.read(net, "game")["screen"] == "raw"
    wrong = client.post("/api/play-export", json={"slug": "game", "targets": ["app"], "build_mode": "recompiled",
                                                  "runtime": "gba-recomp"}).json()
    assert "Your matched C" in wrong["error"], "the ROM's translation is never exported"


# ---- the homemade game, really exported ----

@needs_tools
@pytest.mark.skipif(toolchains.installed("gba-recomp") is None, reason="needs gba-recomp")
def test_the_demos_export_holds_no_byte_of_its_rom(tmp_path, monkeypatch):
    from decompnet.forks import csource
    from tests.test_gba_matched import DEMO

    rom = demo_builder().build(tmp_path / "demo")
    image = rom.read_bytes()
    from elftools.elf.elffile import ELFFile

    with open(tmp_path / "demo" / "demobounce.elf", "rb") as f:
        symbols = [s for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols() if s.name]
    text = (DEMO / "play.c").read_text()
    rows = [{"name": s.name, "vram": s["st_value"] & ~1, "size": s["st_size"] or 4, "thumb": bool(s["st_value"] & 1),
             "c": csource.get(text, s.name) if csource.find(text, s.name) else None}
            for s in symbols if s["st_info"]["type"] == "STT_FUNC" and s["st_value"] >> 24 == 8]
    net, root = make_project(tmp_path, image, rows, {s.name: s["st_value"] & ~1 for s in symbols},
                             (DEMO / "play.h").read_text())
    kind = "window" if sys.platform == "darwin" else "app"
    result = export.export(net, "game", kind, quiet)
    dest = Path(result["folder"])
    ours = [p for p in files(dest) if p.name not in ("recomp", "recomp.exe")]  # (the pinned release holds no game)
    assert any(p.name.startswith("matched.") for p in ours)
    for p in ours:
        assert export.rom_bytes_in(p, image, run=16, step=1, varied=6) is None, p
        data = p.read_bytes()
        assert str(root).encode() not in data and str(Path.home()).encode() not in data, f"{p} names this computer's folders"
    if sys.platform == "darwin":
        library = next(p for p in ours if p.suffix == ".dylib")
        arches = subprocess.run(["lipo", "-archs", str(library)], capture_output=True, text=True).stdout.split()
        assert {"arm64", "x86_64"} <= set(arches)
        assert subprocess.run(["codesign", "--verify", "--deep", str(next(dest.glob("*.app")))]).returncode == 0
    # the guard the export itself runs: a library with the ROM's bytes in it is refused
    build = matched.build

    def leaky(*args, **how):
        summary = build(*args, **how)
        with open(how["target"], "ab") as f:
            f.write(image[0x200:0x400])
        return summary

    monkeypatch.setattr(matched, "build", leaky)
    with pytest.raises(NetworkError, match="holds bytes of the ROM"):
        export.export(net, "game", "app", quiet)
