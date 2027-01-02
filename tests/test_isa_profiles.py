"""An IDO function whose code shows the other instruction set than the project's flags gets its own profile."""
import json
from types import SimpleNamespace

import pytest

from decompnet import toolchains
from decompnet.app import isa_profiles, unverified_profiles
from decompnet.app.engine import RomNetwork


def code(*words):
    return b"".join(word.to_bytes(4, "big") for word in words)


MIPS1 = code(0x8C820000, 0x00000000, 0x24420001, 0x03E00008, 0x00000000)  # lw; a nop before the value is used
MIPS2 = code(0x8C820000, 0x24420001, 0x00000000, 0x03E00008, 0x00000000)  # lw; used at once
SILENT = code(0x03E00008, 0x24020001)
DEFAULT = {"toolchain": "ido-7.1", "flags": ["-O2", "-mips2"]}
OWN = {"toolchain": "ido-7.1", "flags": ["-O1", "-mips2"]}
RANGE = {"toolchain": "ido-7.1", "flags": ["-O3", "-mips2"], "start": 0x80002000, "end": 0x80003000}


@pytest.fixture
def game(tmp_path, monkeypatch):
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    rows = [("wrong", 0x80001000, "open", MIPS1), ("right", 0x80001100, "open", MIPS2),
            ("silent", 0x80001200, "open", SILENT), ("set", 0x80001300, "open", MIPS1),
            ("ranged", 0x80002000, "open", MIPS1), ("done", 0x80001400, "matched", MIPS1)]
    with net.store.tx() as db:
        cfg = {"kind": "rom", "platform": "n64", "compiler": DEFAULT, "compiler_ranges": [RANGE],
               "function_compilers": {f"{0x1300}:{0x80001300}": {"vram": 0x80001300, "function": "set", **OWN}}}
        pid = db.execute("INSERT INTO projects(slug,name,root,config) VALUES(?,?,?,?)",
                         ("demo", "Demo", str(tmp_path), json.dumps(cfg))).lastrowid
        for name, vram, status, target in rows:
            db.execute("INSERT INTO functions(project_id,name,vram,rom_offset,size,n_insns,target,status,best_score,"
                       "best_source) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (pid, name, vram, vram - 0x80000000, len(target), len(target) // 4, target, status, 900,
                        f"int {name}(void){{return 0;}}"))
    monkeypatch.setattr(toolchains, "installed", lambda _: {"parts": ["pinned"]})

    def judge(proj, fn, tc, flags, source):
        return False, SimpleNamespace(score=10 if "-mips1" in flags else 900, bytes_match=False), ""
    monkeypatch.setattr(net, "_judge_with", judge)
    return net


def test_only_the_default_profile_the_code_refutes_is_replaced_and_the_saved_best_is_scored_again(game):
    proj = game.project_row("demo")
    assert [entry["function"] for entry in isa_profiles.wanted(game, proj).values()] == ["wrong"]
    assert isa_profiles.apply(game, proj) == 1
    proj = game.project_row("demo")
    entries = game.cfg(proj)["function_compilers"]
    added = entries[f"{0x1000}:{0x80001000}"]
    assert added["flags"] == ["-O2", "-mips1"] and len(entries) == 2 and game.cfg(proj)["compiler"] == DEFAULT
    assert game._function("wrong", "demo")["best_score"] == 10 and game._function("set", "demo")["best_score"] == 900
    assert isa_profiles.apply(game, proj) == 0
    # the code is its own proof: Recheck unverified settings keeps it
    assert [fn["name"] for _, _, fn in unverified_profiles.unverified(game, proj)] == ["set"]


def test_a_function_put_back_on_the_default_is_left_there(game):
    proj = game.project_row("demo")
    cfg = game.cfg(proj)
    cfg["function_compilers"][f"{0x1000}:{0x80001000}"] = {"vram": 0x80001000, "function": "wrong", **DEFAULT}
    with game.store.tx() as db:
        db.execute("UPDATE projects SET config=? WHERE id=?", (json.dumps(cfg), proj["id"]))
    assert isa_profiles.wanted(game, game.project_row("demo")) == {}


def test_nothing_changes_with_automatic_compiler_changes_off(game, monkeypatch):
    monkeypatch.setattr(game, "auto_adjusts", lambda proj: False)
    assert isa_profiles.apply(game, game.project_row("demo")) == 0
