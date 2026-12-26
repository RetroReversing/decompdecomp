"""A Game Boy Advance export reports its progress to ByteMatch: units for objdiff, the fields a sync reads, and an
older export brought up to date."""
import json
import subprocess
import sys

import pytest

from decompnet import toolchains
from decompnet.app import build_tools, bytematch
from decompnet.consoles.gba import export as gba_export

from .test_gba import _game_function, gba_project  # noqa: F401


def _matched_export(net, slug, out):
    agent, _ = net.local_agent("bytematch")
    for function in ("abs_s32", "checksum_save"):
        name, source = _game_function(net, slug, function)
        net.attempt(agent, name, source, slug)
    return gba_export.export_gba(net, slug, out, log=lambda *_: None)


def test_export_carries_what_a_sync_and_objdiff_read(gba_project, tmp_path):  # noqa: F811
    net, slug = gba_project
    out = tmp_path / "repo"
    _matched_export(net, slug, out)
    manifest = json.loads((out / "build.json").read_text())
    assert all({"name", "seg", "vram", "rom"} <= fn.keys() for fn in manifest["functions"])
    units = {u["name"]: u for u in json.loads((out / "objdiff.json").read_text())["units"]}
    assert len(units) == len(manifest["functions"])
    done = [fn for fn in manifest["functions"] if fn.get("c")]
    assert done and all(units[f"game/{fn['name']}"]["metadata"]["complete"] for fn in done)
    assert bytematch.artifact_name(out, manifest, slug) == f"{(out / 'baserom.gba').read_bytes()[0xAC:0xB0].decode()}_report"
    # the standalone build makes objdiff's target objects
    run = subprocess.run([sys.executable, "build.py", "targets"], cwd=out, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert all((out / "build/asm/fn" / f"{fn['name']}.o").is_file() for fn in manifest["functions"][:3])


@pytest.mark.skipif(toolchains.installed("objdiff-cli") is None, reason="needs objdiff-cli")
def test_the_report_agrees_with_the_build_and_shows_inline_assembly(gba_project, tmp_path):  # noqa: F811
    """Every function whose C links to the game's bytes is matched in objdiff's own report. One whose C holds inline
    assembly (marked here, as asm_type.py marks it) has a category of its own and isn't counted as C."""
    net, slug = gba_project
    out = tmp_path / "repo"
    before = _matched_export(net, slug, out)
    proj = net.project_row(slug)
    marked = _game_function(net, slug, "checksum_save")[0]
    with net.store.tx() as db:
        db.execute("UPDATE functions SET inline_asm=2 WHERE project_id=? AND name=?", (proj["id"], marked))
    try:
        result = gba_export.export_gba(net, slug, out, log=lambda *_: None)
        functions = bytematch.app_functions(net.store, proj)
    finally:
        with net.store.tx() as db:
            db.execute("UPDATE functions SET inline_asm=0 WHERE project_id=? AND name=?", (proj["id"], marked))
    assert result["identical"] and (result["matched"], result["inline_asm"]) == (before["matched"] - 1, 1)
    assert "1 more are C with a few instructions of inline assembly" in (out / "README.md").read_text()

    def command(stage, argv, log):
        run = subprocess.run(argv, cwd=stage, capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr

    manifest = json.loads((out / "build.json").read_text())
    raw = json.loads(bytematch.generate_report(out, command, lambda *_: None))
    in_c = {f"game/{fn['name']}" for fn in manifest["functions"] if fn.get("c")}
    scores = {unit["name"]: unit["functions"][0].get("fuzzy_match_percent") for unit in raw["units"] if unit["name"] in in_c}
    assert len(scores) == before["matched"] and set(scores.values()) == {100.0}, scores
    published = json.loads(bytematch.generate_report(out, command, lambda *_: None, verified_manifest=manifest,
                                                     functions=functions))
    for report in (raw, published):
        category = next(c for c in report["categories"] if c["id"] == "inline_asm")
        assert (category["measures"]["matched_functions"], category["measures"]["total_functions"]) == (1, 1)


def test_an_older_export_is_migrated(gba_project, tmp_path):  # noqa: F811
    net, slug = gba_project
    out = tmp_path / "repo"
    _matched_export(net, slug, out)
    manifest = json.loads((out / "build.json").read_text())
    for fn in manifest["functions"]:
        for key in ("seg", "vram", "rom"):
            fn.pop(key, None)
    (out / "build.json").write_text(json.dumps(manifest))
    (out / "objdiff.json").unlink()
    manifest = json.loads((out / "build.json").read_text())
    assert gba_export.migrate_export(out, manifest) == {"build.json", "objdiff.json"}
    again = json.loads((out / "build.json").read_text())
    assert all({"seg", "vram", "rom"} <= fn.keys() for fn in again["functions"])
    assert gba_export.migrate_export(out, again) == set()
    assert build_tools.hashes(out) == {"build.py": build_tools._digest(build_tools._template("build.py", "gba"))}


def test_a_function_is_built_against_its_own_source_files_header(gba_project, tmp_path):  # noqa: F811
    """An imported decomp keeps one header per source file, and a match is judged against it. The export wrote only
    the shared one, so `getNextBlock` stopped its rebuild at "`SaveState' undeclared"."""
    net, slug = gba_project
    proj = net.project_row(slug)
    agent, _ = net.local_agent("unit-header")
    name, source = _game_function(net, slug, "abs_s32")
    unit, store = "local_source_1", net.project_store(proj["id"])
    with store.tx() as db:
        db.execute("UPDATE functions SET unit=? WHERE project_id=? AND name=?", (unit, proj["id"], name))
        db.execute("INSERT INTO context_versions(project_id,version,header,agent_id,message,created_at,unit) "
                   "VALUES(?,?,?,?,?,0,?)", (proj["id"], 1000, net._context(proj["id"], "")["header"]
                                             + "\ntypedef struct { int slot; } SaveState;\n", agent.id, "its own", unit))
    try:
        net.attempt(agent, name, "void load(SaveState *);\n" + source, slug)
        out = tmp_path / "repo"
        result = gba_export.export_gba(net, slug, out, log=lambda *_: None)
        assert result["identical"], result["log"]
        assert (out / "src" / f"{name}.c").read_text().startswith(f'#include "common_{unit}.h"\n')
        assert "SaveState" in (out / "include" / f"common_{unit}.h").read_text()
    finally:
        with store.tx() as db:
            db.execute("UPDATE functions SET unit='' WHERE project_id=? AND name=?", (proj["id"], name))
            db.execute("DELETE FROM context_versions WHERE unit=?", (unit,))


def test_the_export_files_functions_in_their_folders_and_the_save_keeps_no_copy(gba_project, tmp_path):  # noqa: F811
    from decompnet.app import build_copies

    net, slug = gba_project
    pid = net.project_row(slug)["id"]
    store = net.project_store(pid)
    out = tmp_path / "repo"
    try:
        with store.tx() as db:
            db.execute("UPDATE functions SET source_folder='math/fixed' WHERE project_id=? AND name=?",
                       (pid, _game_function(net, slug, "abs_s32")[0]))
        _matched_export(net, slug, out)
        filed, flat = (_game_function(net, slug, name)[0] for name in ("abs_s32", "checksum_save"))
        files = {fn["name"]: fn.get("c") for fn in json.loads((out / "build.json").read_text())["functions"]}
        assert files[filed] == f"src/math/fixed/{filed}.c" and files[flat] == f"src/{flat}.c"
        assert (out / files[filed]).is_file() and not (out / "src" / f"{filed}.c").exists()
        run = subprocess.run([sys.executable, "build.py"], cwd=out, capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
        # what the export wrapped each in is no difference: progress/src/ needs none of them
        assert {filed: files[filed], flat: files[flat]}.items() <= build_copies.in_build(net, pid, out).items()
    finally:
        with store.tx() as db:
            db.execute("UPDATE functions SET source_folder=NULL WHERE project_id=?", (pid,))
