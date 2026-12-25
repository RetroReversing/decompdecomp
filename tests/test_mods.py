"""Mods (the Modding tab, docs/MODDING.md): a mod in N64Recomp's format, read from its C, applied to a decomp's own
source, kept as files, shared as a zip, exported for the console's recompiler and built into the port."""

import io
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from decompnet.app import mods as app_mods
from decompnet.app.engine import RomNetwork
from decompnet.consoles import CONSOLES, get
from decompnet.mods import api, native, store
from decompnet.mods import manifest as manifests
from decompnet.network import NetworkError

STATIC = Path(__file__).parents[1] / "src/decompnet/app/static"
NODE = shutil.which("node")
CC = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")

GAME = {
    "score_add.c": '#include "common.h"\n\ns32 score_add(s32 points, s32 bonus) {\n    gScore += points + bonus;\n    return gScore;\n}\n',
    "speed_get.c": '#include "common.h"\n\ns32 speed_get(void) {\n    return 3;\n}\n',
    "tick.c": '#include "common.h"\n\nvoid tick(void) {\n    score_add(speed_get(), 0);\n}\n',
}
MOD = '''#include "modding.h"
#include "common.h"

// RECOMP_PATCH in a comment is not a use
RECOMP_DECLARE_EVENT(on_score(s32 total));

RECOMP_PATCH s32 speed_get(void) {
    return 10;
}

RECOMP_HOOK("score_add") void before_score(s32 points, s32 bonus) {
    gHookArgs = points * 100 + bonus;
}

RECOMP_HOOK_RETURN("score_add") void after_score(void) {
    on_score(recomphook_get_return_s32());
}

RECOMP_CALLBACK(".", on_score) void heard(s32 total) {
    gHeard = total;
}
'''


def applied(mods, game=GAME, names=None):
    names = set(n[:-2] for n in game) if names is None else names
    return native.apply(mods, file_of=lambda n: f"{n}.c" if f"{n}.c" in game else None, text_of=game.get,
                        has_code=lambda n: n in names)


def test_a_manifest_is_written_as_n64recomps_mod_tool_reads_it_and_read_back():
    made = manifests.Manifest(id="fast_text", display_name='Fast "text"', authors=["A", "B"], game_id="mygame",
                              dependencies=["other_mod:1.2.0"], func_reference_syms_file="syms/mygame.syms.toml")
    text = made.text()
    assert '[manifest]\nid = "fast_text"' in text and 'mod_filename = "fast_text"' in text
    assert 'elf_path = "build/mod.elf"' in text and "[inputs]" in text
    assert manifests.parse(text) == made
    for bad in ("1bad", "has-dash", "x"):
        with pytest.raises(NetworkError, match="id"):
            manifests.Manifest(id=bad).checked()
    with pytest.raises(NetworkError, match="version"):
        manifests.Manifest(id="ok_mod", version="one").checked()
    with pytest.raises(NetworkError, match=r"\[manifest\]"):
        manifests.parse('title = "not a mod"\n')


def test_the_api_is_read_from_a_mods_source():
    uses, problems = api.scan(MOD + 'RECOMP_IMPORT("*", int recomp_printf(const char* fmt, ...));\n'
                                    'RECOMP_EXPORT void offered(void (*cb)(int), u8 buf[4]) {}\n')
    assert problems == []
    found = {(u.kind, u.function, u.target, u.mod) for u in uses}
    assert found == {("event", "on_score", "", ""), ("patch", "speed_get", "speed_get", ""),
                     ("hook", "before_score", "score_add", ""), ("hook_return", "after_score", "score_add", ""),
                     ("callback", "heard", "on_score", "."), ("import", "recomp_printf", "", "*"),
                     ("export", "offered", "", "")}
    by_name = {u.function: u for u in uses}
    assert by_name["before_score"].signature.names == ("points", "bonus") and by_name["before_score"].line == 11
    assert by_name["recomp_printf"].signature.variadic and by_name["offered"].signature.names == ("cb", "buf")


def test_a_header_defining_the_macros_and_a_misplaced_one_are_told_apart():
    assert api.scan("#define RECOMP_PATCH __attribute__((section(\".recomp_patch\")))\n#ifdef RECOMP_HOOK\n#endif\n") == ([], [])
    _, problems = api.scan('RECOMP_HOOK(score_add) void f(void) {}\nRECOMP_PATCH int x;\n')
    assert len(problems) == 2 and "in quotes" in problems[0] and "line 2" in problems[1]


def test_a_patch_sets_the_games_function_aside_and_a_hook_wraps_it():
    out = applied([native.Mod("fast", {"main.c": MOD})])
    assert out.problems == {} and out.applied == ["fast"]
    assert out.patched == {"speed_get": ["fast"]} and out.hooked == {"score_add": ["fast"]}
    assert "s32 mod_original_speed_get(void) {" in out.sources["speed_get.c"]
    assert "speed_get(void)" not in out.sources["speed_get.c"].replace("mod_original_speed_get(void)", "")
    wrapped = out.sources["score_add.c"]
    assert "s32 mod_original_score_add(s32 points, s32 bonus) {" in wrapped
    assert wrapped.index("before_score(points, bonus);") < wrapped.index("mod_original_score_add(points, bonus);") \
        < wrapped.index("after_score();") < wrapped.index("return mod_result;")
    assert "tick.c" not in out.sources  # a caller is untouched: it calls the same name
    glue = out.sources["mod_fast_main.c"]
    assert glue.startswith(MOD.rstrip("\n")) and "void on_score(s32 total) {\n    heard(total);\n}" in glue
    assert "recomphook_get_return_s32" in out.sources[native.RUNTIME] and native.HEADER in out.headers


@pytest.mark.skipif(CC is None, reason="needs a C compiler")
def test_a_modded_game_compiles_and_does_what_the_mod_says(tmp_path):
    """The whole point, run for real: the patched speed, the hook's arguments, and the result a return hook reads."""
    out = applied([native.Mod("fast", {"main.c": MOD})])
    files = {**GAME, **out.sources, **out.headers,
             "common.h": "typedef int s32;\nextern s32 gScore, gHookArgs, gHeard;\ns32 score_add(s32, s32);\ns32 speed_get(void);\nvoid tick(void);\n",
             "main.c": '#include <stdio.h>\n#include "common.h"\ns32 gScore, gHookArgs, gHeard;\n'
                       'int main(void) { tick(); printf("%d %d %d\\n", gScore, gHookArgs, gHeard); return 0; }\n'}
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    sources = [str(tmp_path / n) for n in files if n.endswith(".c")]
    subprocess.run([CC, "-I", str(tmp_path), *sources, "-o", str(tmp_path / "game")], check=True, capture_output=True, timeout=120)
    ran = subprocess.run([str(tmp_path / "game")], capture_output=True, text=True, timeout=30)
    assert ran.stdout.split() == ["10", "1000", "10"]  # without the mod: 3 0 0


def test_a_modded_file_set_compiles_and_links_with_the_ports_own_compiler(tmp_path):
    """The port compiles for wasm32 with its own flags, where a call that disagrees with its definition traps: the
    renamed original, the wrapper and the mod's file must come out as the functions the build places."""
    from decompnet import toolchains
    from decompnet.port.wasm import build

    if toolchains.installed("zig") is None or not toolchains.binary("zig").is_file():
        pytest.skip("needs the pinned zig (Compilers & tools)")
    out = applied([native.Mod("fast", {"main.c": MOD})])
    files = {**GAME, **out.sources, **out.headers,
             "common.h": "typedef int s32;\nextern s32 gScore, gHookArgs, gHeard;\ns32 score_add(s32, s32);\ns32 speed_get(void);\n",
             "data.c": '#include "common.h"\ns32 gScore, gHookArgs, gHeard;\n'}
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    env = {**__import__("os").environ, "ZIG_GLOBAL_CACHE_DIR": str(tmp_path / "zig"), "ZIG_LOCAL_CACHE_DIR": str(tmp_path / "zig")}
    zig, objects = str(toolchains.binary("zig")), []
    for name in (n for n in files if n.endswith(".c")):
        objects.append(str(tmp_path / (name[:-2] + ".o")))
        done = subprocess.run([zig, "cc", *build.IR_FLAGS, "-I", str(tmp_path), "-c", str(tmp_path / name), "-o", objects[-1]],
                              capture_output=True, text=True, env=env, timeout=600)
        assert done.returncode == 0, done.stderr
    # as the build links (build.LINK_FLAGS), less the 4 GB memory, and with a signature mismatch an error, not a warning
    done = subprocess.run([zig, "wasm-ld", "-o", str(tmp_path / "game.wasm"), *objects, "--no-entry", "--export-all",
                           "--fatal-warnings"], capture_output=True, text=True, env=env, timeout=600)
    assert done.returncode == 0, done.stderr
    module = (tmp_path / "game.wasm").read_bytes()
    for name in (b"score_add", b"mod_original_score_add", b"mod_original_speed_get", b"before_score", b"on_score",
                 b"recomphook_get_return_s32"):
        assert name in module, name


def test_a_mod_with_a_problem_is_left_out_whole_and_says_why():
    fast = native.Mod("fast", {"main.c": MOD})
    clash = native.Mod("clash", {"a.c": 'RECOMP_PATCH s32 speed_get(void) { return 1; }\n'
                                        'RECOMP_PATCH void tick(void) {}\n'})
    out = applied([fast, clash])
    assert out.applied == ["fast"] and "fast already replaces speed_get" in out.problems["clash"][0]
    assert "tick.c" not in out.sources  # its other patch isn't applied either
    cases = {
        'RECOMP_HOOK("no_c_yet") void h(void) {}\n': "has none in this project yet: match it first",
        'RECOMP_HOOK("missing") void h(void) {}\n': "has none in this project yet",
        'RECOMP_PATCH void missing(void) {}\n': "no function called missing",
        'RECOMP_HOOK("speed_get") void h(void) {}\n': "replaced by fast",
        'RECOMP_HOOK("score_add") void h(s32 only) {}\n': "takes 1 arguments and score_add takes 2",
        'RECOMP_HOOK_RETURN("score_add") void h(s32 r) {}\n': "a return hook takes no arguments",
        'RECOMP_IMPORT("fast", void nothing(void));\n': "fast exports no function called nothing",
        'RECOMP_IMPORT("absent", void f(void));\n': "isn't among the mods being built",
        'RECOMP_CALLBACK("fast", on_nothing) void h(void) {}\n': "fast declares no event called on_nothing",
        'RECOMP_HOOK("static_fn") void h(void) {}\nRECOMP_PATCH void static_fn(void) {}\n': "static_fn is static",
        'RECOMP_HOOK("variadic") void h(void) {}\n': "can't be wrapped",
    }
    game = {**GAME, "static_fn.c": "static void static_fn(void) {\n}\n", "variadic.c": "void variadic(char *f, ...) {\n}\n"}
    names = {n[:-2] for n in game} | {"no_c_yet"}
    for source, why in cases.items():
        problems = applied([fast, native.Mod("other", {"x.c": source})], game, names).problems
        assert why in " ".join(problems.get("other", [])), (source, problems)


def test_a_patch_of_a_function_with_no_c_yet_is_its_definition_and_an_entry_hook_may_take_no_arguments():
    mod = native.Mod("m", {"m.c": 'RECOMP_PATCH void unmatched(void) {}\nRECOMP_HOOK("score_add") void peek(void) {}\n'})
    out = applied([mod], names={"unmatched", "score_add"})
    assert out.problems == {} and "unmatched has no C in this project yet" in out.notes[0]
    assert "void peek(void);" in out.sources["score_add.c"] and "    peek();" in out.sources["score_add.c"]


def test_the_runtimes_own_events_are_noted_not_refused():
    out = applied([native.Mod("m", {"m.c": 'RECOMP_CALLBACK("*", recomp_on_init) void start(void) {}\n'})])
    assert out.problems == {} and "only N64Recomp raises" in out.notes[0]


def test_mods_are_folders_of_files_and_a_shared_zip_brings_one_back(tmp_path):
    root = tmp_path / "mods"
    folder = store.create(root, manifests.Manifest(id="fast_text", authors=["me"]), 'RECOMP_HOOK("f") void h(void) {}')
    assert (folder / "mod.toml").is_file() and 'RECOMP_HOOK("f")' in (folder / "src" / "main.c").read_text()
    with pytest.raises(NetworkError, match="already has a mod"):
        store.create(root, manifests.Manifest(id="fast_text"))
    store.write_file(root, "fast_text", "include", "mine.h", "#define FAST 1\n")
    for folder_name, name in (("src", "../escape.c"), ("src", "notes.txt"), ("build", "x.c"), ("include", ".hidden.h")):
        with pytest.raises(NetworkError):
            store.write_file(root, "fast_text", folder_name, name, "")
    with pytest.raises(NetworkError, match="isn't a mod's id"):
        store.read(root, "../fast_text")
    assert store.ids(root) == ["fast_text"]
    packed = store.pack(root, "fast_text", {"README.md": "hello", "syms/game.syms.toml": "# symbols"})
    names = set(zipfile.ZipFile(io.BytesIO(packed)).namelist())
    assert names == {"fast_text/mod.toml", "fast_text/src/main.c", "fast_text/include/mine.h", "fast_text/README.md",
                     "fast_text/syms/game.syms.toml"}
    other = tmp_path / "elsewhere"
    assert store.unpack(other, packed) == "fast_text"
    taken = store.read(other, "fast_text")
    assert taken["files"]["include"] == {"mine.h": "#define FAST 1\n"} and taken["manifest"].authors == ["me"]
    assert not (other / "fast_text" / "syms").exists() and not (other / "fast_text" / "README.md").exists()
    with pytest.raises(NetworkError, match="already has a mod"):
        store.unpack(other, packed)
    store.delete(root, "fast_text")
    assert store.ids(root) == []


def test_a_zip_that_isnt_a_mod_or_reaches_outside_is_refused(tmp_path):
    def zipped(files):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            for name, text in files.items():
                archive.writestr(name, text)
        return out.getvalue()
    toml = manifests.Manifest(id="ok_mod").text()
    with pytest.raises(NetworkError, match="isn't a zip"):
        store.unpack(tmp_path, b"not a zip")
    with pytest.raises(NetworkError, match="one mod.toml"):
        store.unpack(tmp_path, zipped({"src/main.c": ""}))
    with pytest.raises(NetworkError, match="id"):
        store.unpack(tmp_path, zipped({"mod.toml": toml.replace("ok_mod", "../../evil")}))
    assert store.unpack(tmp_path, zipped({"mod.toml": toml, "src/main.c": "int x;\n", "src/../../evil.c": "", "src/tool.exe": "MZ",
                                          "build/mod.elf": "ELF"})) == "ok_mod"
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == ["main.c", "mod.toml"]


def test_a_broken_manifest_is_listed_with_its_reason_not_lost(tmp_path):
    store.create(tmp_path, manifests.Manifest(id="hand_edited"))
    (tmp_path / "hand_edited" / "mod.toml").write_text("[manifest\n")
    record = store.read(tmp_path, "hand_edited")
    assert "isn't valid TOML" in record["problem"] and "main.c" in record["files"]["src"]
    with pytest.raises(NetworkError, match="until its manifest is fixed"):
        store.pack(tmp_path, "hand_edited")


def test_the_n64_adds_the_games_reference_symbols_to_a_recompiler_export():
    console = get("n64")
    segments = [{"name": "main", "rom_start": 0x1000, "rom_end": 0x3000, "vram": 0x80000400}]
    functions = [{"name": "score_add", "vram": 0x80000400, "rom": 0x1000, "size": 0x20},
                 {"name": ".L80000420", "vram": 0x80000420, "rom": 0x1020, "size": 8}]
    manifest, files = console.recomp_mods.files(manifests.Manifest(id="fast_text", game_id="My Game"), segments, functions,
                                                [{"name": "gScore", "vram": 0x80001000}, {"name": "far", "vram": 0x90000000}])
    assert manifest.func_reference_syms_file == "syms/my_game.syms.toml"
    assert manifest.data_reference_syms_files == ["syms/my_game.datasyms.toml"]
    assert '{ name = "score_add", vram = 0x80000400, size = 0x20 }' in files["syms/my_game.syms.toml"]
    assert ".L80000420" not in files["syms/my_game.syms.toml"]  # an assembler's label isn't a C name to patch
    assert '{ name = "gScore", vram = 0x80001000 }' in files["syms/my_game.datasyms.toml"] and "far" not in files["syms/my_game.datasyms.toml"]
    assert "RecompModTool" in files["README.md"] and "fast_text.nrm" in files["README.md"]
    assert all(c.recomp_mods is None or (c.recomp_mods.NAME and callable(c.recomp_mods.files)) for c in CONSOLES)


def project(tmp_path, platform="n64"):
    net = RomNetwork(tmp_path / "home.db", tmp_path)
    root = tmp_path / "game"
    root.mkdir()
    config = {"kind": "rom", "platform": platform, "big_endian": True, "rom": {"file": "game.z64"},
              "segments": [{"name": "main", "rom_start": 0x1000, "rom_end": 0x3000, "vram": 0x80000400}]}
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug, name, root, arch, config) VALUES(?,?,?,?,?)",
                         ("game", "game", str(root), "mips", json.dumps(config))).lastrowid
        db.execute("INSERT INTO context_versions(project_id, version, header, created_at) VALUES(?,1,'',0)", (pid,))
        for i, (file, text) in enumerate(GAME.items()):
            db.execute("INSERT INTO functions(project_id, name, size, n_insns, vram, rom_offset, target, relocs, status, "
                       "matched_source) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (pid, file[:-2], 16, 4, 0x80000400 + 16 * i, 0x1000 + 16 * i, bytes(16), "[]", "matched", text))
        db.execute("INSERT INTO functions(project_id, name, size, n_insns, vram, rom_offset, target, relocs) "
                   "VALUES(?,?,?,?,?,?,?,?)", (pid, "func_80000430", 16, 4, 0x80000430, 0x1030, bytes(16), "[]"))
        db.execute("INSERT INTO symbols(project_id,name,address,size,kind) VALUES(?,?,?,?,?)", (pid, "gScore", 0x80001000, 4, "data"))
    return net, root


def test_the_tab_lists_each_mod_with_what_it_changes_and_what_stops_it(tmp_path, monkeypatch):
    net, root = project(tmp_path)
    assert app_mods.status(net, "game")["mods"] == []
    made = app_mods.create(net, "game", {"id": "fast", "display_name": "Fast", "authors": "me, you"})
    assert made == {"id": "fast", "spec_waiting": False} and (root / "mods" / "fast" / "mod.toml").is_file()
    starter = app_mods.detail(net, "game", "fast")
    assert starter["manifest"]["authors"] == ["me", "you"] and starter["manifest"]["game_id"] == "game"
    assert 'RECOMP_HOOK("' in starter["files"]["src"]["main.c"]  # an example on a function the project has C for
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "main.c", "text": MOD})
    listed = app_mods.status(net, "game")
    assert listed["recomp"] == "N64Recomp" and listed["play"] is True and listed["functions"] == 4
    mod = listed["mods"][0]
    assert mod["problems"] == [] and mod["enabled"] is False
    assert {(u["kind"], u["target"], u["known"], u["has_c"]) for u in mod["uses"] if u["kind"] in ("patch", "hook")} == {
        ("patch", "speed_get", True, True), ("hook", "score_add", True, True)}
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "more.c",
                                "text": 'RECOMP_HOOK("func_80000430") void early(void) {}\n'})
    assert "match it first" in app_mods.status(net, "game")["mods"][0]["problems"][0]
    app_mods.enable(net, "game", "fast", True)
    with pytest.raises(NetworkError, match="can't be built into the game yet"):
        app_mods.build_plan(net, "game")
    app_mods.enable(net, "game", "fast", False)
    app_mods.remove(net, "game", {"id": "fast", "folder": "src", "name": "more.c"})
    with pytest.raises(NetworkError, match="keeps its id"):
        store.save_manifest(root / "mods", "fast", manifests.Manifest(id="other"))
    app_mods.save(net, "game", {"id": "fast", "manifest": {"display_name": "Faster", "version": "1.1.0", "authors": ["me"]}})
    assert app_mods.status(net, "game")["mods"][0]["version"] == "1.1.0"

    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")
    shared = app_mods.export(net, "game", "fast", "recomp")
    names = set(zipfile.ZipFile(shared["path"]).namelist())
    assert shared["symbols"] and {"fast/mod.toml", "fast/src/main.c", "fast/README.md", "fast/syms/game.syms.toml"} <= names
    exported = zipfile.ZipFile(shared["path"]).read("fast/mod.toml").decode()
    assert 'func_reference_syms_file = "syms/game.syms.toml"' in exported
    assert 'func_reference_syms_file = ""' in (root / "mods" / "fast" / "mod.toml").read_text()  # the folder's stays the author's
    modded = app_mods.export(net, "game", "fast", "native")
    assert modded["changed"] == ["score_add.c", "speed_get.c"]
    assert {"fast-native/changed/score_add.c", "fast-native/mods/mod_fast_main.c", "fast-native/mods/modding.h",
            "fast-native/mods/mods_runtime.c", "fast-native/README.md"} <= set(zipfile.ZipFile(modded["path"]).namelist())

    app_mods.remove(net, "game", {"id": "fast"})
    assert app_mods.import_zip(net, "game", shared["path"]) == {"id": "fast"}
    assert app_mods.detail(net, "game", "fast")["files"]["src"]["main.c"] == MOD
    with pytest.raises(NetworkError, match="no file"):
        app_mods.import_zip(net, "game", str(tmp_path / "absent.zip"))


NRM_MOD = '''#include "modding.h"
#include <stdint.h>

RECOMP_IMPORT("*", int recomp_printf(const char* fmt, ...));
RECOMP_IMPORT("*", s32 recomphook_get_return_s32(void));
RECOMP_DECLARE_EVENT(on_score(s32 total));
static int32_t calls;

RECOMP_PATCH s32 speed_get(void) {
    return 10 + gScore;
}

RECOMP_HOOK("score_add") void before_score(s32 points, s32 bonus) {
    calls += points;
    recomp_printf("score");
}

RECOMP_HOOK_RETURN("score_add") void after_score(void) {
    on_score(recomphook_get_return_s32());
}

RECOMP_EXPORT s32 fast_calls(void) {
    return calls;
}

RECOMP_CALLBACK(".", on_score) void heard(s32 total) {
    calls = total + score_add(1, 2);
}
'''
NRM_HEADER = "typedef int s32;\nextern s32 gScore;\ns32 score_add(s32 points, s32 bonus);\ns32 speed_get(void);\n"


def nrm_inputs(mod_id="fast"):
    recomp = get("n64").recomp_mods
    segments = [{"name": "main", "rom_start": 0x1000, "rom_end": 0x3000, "vram": 0x80000400}]
    functions = [{"name": "score_add", "vram": 0x80000400, "rom": 0x1000, "size": 0x20},
                 {"name": "speed_get", "vram": 0x80000420, "rom": 0x1020, "size": 0x10}]
    return recomp.files(manifests.Manifest(id=mod_id, display_name="Fast", authors=["me"], game_id="my_game"), segments,
                        functions, [{"name": "gScore", "vram": 0x80001000}])


def test_the_mod_tool_is_pinned_from_the_recompilers_own_source_and_the_template_is_the_builds():
    from decompnet import toolchains

    tool, recompiler = toolchains.get("recompmodtool"), toolchains.get("n64recomp")
    assert tool.build == "recompmodtool" and tool.license == "MIT" and {"cmake", "zig"} <= set(tool.requires)
    assert [(p["url"], p["sha256"]) for p in tool.parts] == [(p["url"], p["sha256"]) for p in recompiler.parts]
    recomp = get("n64").recomp_mods
    assert recomp.TOOLS == ("zig", "recompmodtool") and all(toolchains.get(t) for t in recomp.TOOLS)
    # the sections RecompModTool reads, and the same macro names as the native header: one source, both ways
    for macro in re.findall(r"#define (RECOMP_\w+)", recomp.MODDING_H):
        assert f"#define {macro}" in api.NATIVE_HEADER, macro
    assert '".recomp_hook_return." func' in recomp.MODDING_H and "RAMBASE" in recomp.LINKER_SCRIPT
    assert "-mno-abicalls" in recomp.CFLAGS and "--emit-relocs" in recomp.LDFLAGS
    # the same source is one the native build reads: an event without `void`, the mod itself as "."
    out = applied([native.Mod("fast", {"main.c": NRM_MOD})])
    assert not out.problems and "speed_get.c" in out.sources and "score_add.c" in out.sources
    assert "no return type" in api.scan("RECOMP_DECLARE_EVENT(void on_score(s32 total));")[1][0]
    named = applied([native.Mod("fast", {"main.c": NRM_MOD.replace('RECOMP_CALLBACK(".",', 'RECOMP_CALLBACK("fast",')})])
    assert 'names itself "."' in named.problems["fast"][0]


def _nrm_tools():
    from decompnet import toolchains

    if any(toolchains.installed(t) is None for t in get("n64").recomp_mods.TOOLS):
        return None
    return {t: toolchains.binary(t) for t in get("n64").recomp_mods.TOOLS}


@pytest.mark.skipif(_nrm_tools() is None, reason="needs the zig and recompmodtool tools")
def test_a_mod_is_built_into_the_file_a_recompiled_port_loads():
    recomp = get("n64").recomp_mods
    manifest, symbols = nrm_inputs()
    said = []
    name, data = recomp.build(manifest, {"main.c": NRM_MOD}, {}, symbols=symbols, game_header=NRM_HEADER,
                              tools=_nrm_tools(), log=said.append)
    archive = zipfile.ZipFile(io.BytesIO(data))
    assert name == "fast.nrm" and set(archive.namelist()) == {"mod_syms.bin", "mod_binary.bin", "mod.json"}
    described = json.loads(archive.read("mod.json"))
    assert described["id"] == "fast" and described["game_id"] == "my_game" and described["display_name"] == "Fast"
    assert len(archive.read("mod_binary.bin")) >= 0x40 and len(archive.read("mod_binary.bin")) % 4 == 0
    assert b"recomp_printf" in archive.read("mod_syms.bin") and b"fast_calls" in archive.read("mod_syms.bin")
    assert any("compiling src/main.c" in line for line in said)
    assert recomp.build(manifest, {"main.c": NRM_MOD}, {}, symbols=symbols, game_header=NRM_HEADER,
                        tools=_nrm_tools(), log=said.append)[1] == data  # the same mod is the same file
    # what stops a build is said as the tools say it: C that doesn't compile, a function the game doesn't have
    with pytest.raises(RuntimeError, match=r"Compiling src/main.c failed:(.|\n)*src/main.c:\d+"):
        recomp.build(manifest, {"main.c": NRM_MOD + "int broken(void) { return missing_name; }\n"}, {},
                     symbols=symbols, game_header=NRM_HEADER, tools=_nrm_tools(), log=said.append)
    with pytest.raises(RuntimeError, match="RecompModTool"):
        recomp.build(manifest, {"main.c": NRM_MOD + 'RECOMP_HOOK("not_in_the_game") void h(void) {}\n'}, {},
                     symbols=symbols, game_header=NRM_HEADER, tools=_nrm_tools(), log=said.append)
    with pytest.raises(RuntimeError, match="no C to build"):
        recomp.build(manifest, {}, {}, symbols=symbols, game_header=None, tools=_nrm_tools(), log=said.append)


def test_the_tab_builds_a_mod_with_the_consoles_tools_and_saves_it_in_downloads(tmp_path, monkeypatch):
    from decompnet import toolchains

    net, _ = project(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE context_versions SET header=?", (NRM_HEADER,))
    app_mods.create(net, "game", {"id": "fast"})
    assert app_mods.status(net, "game")["build"] is True
    recomp, seen, installed = get("n64").recomp_mods, {}, []
    monkeypatch.setattr(toolchains, "ensure", lambda tool, log=print: installed.append(tool))
    monkeypatch.setattr(toolchains, "binary", lambda tool: Path("/tools") / tool)

    def build(manifest, sources, headers, **given):
        seen.update(given, manifest=manifest, sources=sources)
        return f"{manifest.id}.nrm", b"the mod"

    monkeypatch.setattr(recomp, "build", build)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "main.c", "text": NRM_MOD})
    said = []
    made = app_mods.build(net, "game", "fast", said.append)
    assert made["path"] == str(tmp_path / "user" / "Downloads" / "fast.nrm") and made["recomp"] == "N64Recomp"
    assert Path(made["path"]).read_bytes() == b"the mod" and said[-1] == f"saved {made['path']}"
    assert installed == ["zig", "recompmodtool"] and seen["tools"]["recompmodtool"] == Path("/tools/recompmodtool")
    assert seen["game_header"] == NRM_HEADER and seen["sources"] == {"main.c": NRM_MOD}
    assert seen["manifest"].func_reference_syms_file == "syms/game.syms.toml" and "score_add" in seen["symbols"]["syms/game.syms.toml"]
    assert Path(app_mods.build(net, "game", "fast", said.append)["path"]).name == "fast (2).nrm"  # never over another

    def fails(*a, **k):
        raise recomp.recomp.RecompError("Compiling src/main.c failed:\nsrc/main.c:3:1: error: no")

    monkeypatch.setattr(recomp, "build", fails)
    with pytest.raises(NetworkError, match="src/main.c:3:1: error: no"):
        app_mods.build(net, "game", "fast", said.append)
    app_mods.remove(net, "game", {"id": "fast", "folder": "src", "name": "main.c"})
    with pytest.raises(NetworkError, match="no C to build yet"):
        app_mods.buildable(net, "game", "fast")
    # a computer the tools aren't made for: no Build offered, and the sentence instead of a job
    monkeypatch.setattr(type(toolchains.get("recompmodtool")), "supported", property(lambda self: False))
    assert app_mods.status(net, "game")["build"] is False
    with pytest.raises(NetworkError, match="export the mod's source instead"):
        app_mods.buildable(net, "game", "fast")


def test_a_console_without_a_recompiler_still_checks_and_exports_a_mods_source(tmp_path, monkeypatch):
    net, _ = project(tmp_path, platform="ps2")
    app_mods.create(net, "game", {"id": "fast"})
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "main.c", "text": MOD})
    listed = app_mods.status(net, "game")
    assert listed["recomp"] is None and listed["build"] is False and listed["mods"][0]["problems"] == []
    with pytest.raises(NetworkError, match="export the mod's source instead"):
        app_mods.buildable(net, "game", "fast")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")
    shared = app_mods.export(net, "game", "fast", "recomp")
    assert not shared["symbols"] and set(zipfile.ZipFile(shared["path"]).namelist()) == {"fast/mod.toml", "fast/src/main.c"}
    assert app_mods.export(net, "game", "fast", "native")["changed"] == ["score_add.c", "speed_get.c"]


@pytest.mark.parametrize("platform", ["gc", "pc", "nds"])
def test_a_project_in_its_own_checkout_is_modded_in_its_own_source_files(tmp_path, monkeypatch, platform):
    """Project mode, any console: the functions' C is in the checkout's unit files, and the mods are kept in the
    app's state folder there, not in the decomp's tree."""
    root = tmp_path / "decomp"
    (root / "src").mkdir(parents=True)
    (root / "src/player.c").write_text('#include "player.h"\n\nvoid player_update(Player *p, int frame) {\n    p->x += 1;\n}\n\n'
                                       'int player_speed(void) {\n    return 2;\n}\n')
    (root / "objdiff.json").write_text(json.dumps({"units": [
        {"name": "src/player", "metadata": {"source_path": "src/player.c"}}, {"name": "src/asm_only"}]}))
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,root,config) VALUES(?,?,?,?)",
                         ("game", "game", str(root), json.dumps({"kind": "fork", "platform": platform, "ready": True}))).lastrowid
        for name, unit in (("player_update", "src/player"), ("player_speed", "src/player"), ("boot", "src/asm_only")):
            db.execute("INSERT INTO functions(project_id,name,unit,size,n_insns,status,meta) VALUES(?,?,?,?,?,?,?)",
                       (pid, name, unit, 16, 4, "matched", json.dumps({"symbol": name})))
    app_mods.create(net, "game", {"id": "turbo"})
    assert (root / ".decomp-wtf/mods/turbo/mod.toml").is_file() and not (root / "mods").exists()
    app_mods.save(net, "game", {"id": "turbo", "folder": "src", "name": "main.c", "text":
        '#include "modding.h"\nRECOMP_PATCH int player_speed(void) { return 9; }\n'
        'RECOMP_HOOK("player_update") void each(Player *p, int frame) {}\nRECOMP_HOOK("boot") void early(void) {}\n'})
    listed = app_mods.status(net, "game")
    assert listed["recomp"] is None and listed["play"] is False
    assert "boot has none in this project yet" in listed["mods"][0]["problems"][0]
    app_mods.save(net, "game", {"id": "turbo", "folder": "src", "name": "main.c", "text":
        '#include "modding.h"\nRECOMP_PATCH int player_speed(void) { return 9; }\n'
        'RECOMP_HOOK("player_update") void each(Player *p, int frame) {}\n'})
    assert app_mods.status(net, "game")["mods"][0]["problems"] == []
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")
    modded = app_mods.export(net, "game", "turbo", "native")
    assert modded["changed"] == ["src/player.c"]
    changed = zipfile.ZipFile(modded["path"]).read("turbo-native/changed/src/player.c").decode()
    assert "void mod_original_player_update(Player *p, int frame) {" in changed and "int mod_original_player_speed(void) {" in changed
    assert "    each(p, frame);\n    mod_original_player_update(p, frame);" in changed
    assert (root / "src/player.c").read_text().count("mod_original") == 0  # the checkout itself is never written


def test_only_the_enabled_mods_are_built_in_and_in_the_order_they_were_turned_on(tmp_path):
    net, _ = project(tmp_path)
    with pytest.raises(NetworkError, match="No mod is turned on"):
        app_mods.build_plan(net, "game")
    for mod_id, source in (("second", 'RECOMP_CALLBACK("fast", on_score) void also(s32 total) {}\n'), ("fast", MOD)):
        app_mods.create(net, "game", {"id": mod_id})
        app_mods.save(net, "game", {"id": mod_id, "folder": "src", "name": "main.c", "text": source})
    assert "isn't among the mods being built" in " ".join(
        m["problems"][0] for m in app_mods.status(net, "game")["mods"] if m["id"] == "second")
    app_mods.enable(net, "game", "fast", True)
    app_mods.enable(net, "game", "second", True)
    assert [m["problems"] for m in app_mods.status(net, "game")["mods"]] == [[], []]
    said = []
    out = app_mods.build_plan(net, "game")(dict(GAME), said.append)
    assert "    heard(total);\n    also(total);\n" in out.sources["mod_fast_main.c"] and "mod_second_main.c" in out.sources
    assert "1 functions replaced, 1 hooked" in said[0]
    # the port left the hooked function's file out (the host provides it): the build stops with the reason
    with pytest.raises(NetworkError, match="can't be built into this port"):
        app_mods.build_plan(net, "game")({k: v for k, v in GAME.items() if k != "score_add.c"}, said.append)
    app_mods.remove(net, "game", {"id": "second"})
    assert app_mods.enabled(net, net.project_row("game", sync=False)) == ["fast"]


def test_the_ports_build_takes_the_mods_files_and_keeps_its_own_folder(tmp_path):
    from decompnet.port.wasm import build

    from .test_port_wasm import save

    repo, _ = save(tmp_path)
    (repo / "progress" / "src" / "race_update.c").write_text("void race_update(void) {\n}\n")
    mod = native.Mod("laps", {"main.c": '#include "modding.h"\nRECOMP_HOOK("race_update") void each_frame(void) {}\n'
                                        'RECOMP_PATCH void tokenize(void) {}\n'})
    plan = lambda texts: native.apply([mod], file_of=lambda n: f"{n}.c" if f"{n}.c" in texts else None, text_of=texts.get)  # noqa: E731
    out = tmp_path / "build"
    chosen = build.gather(repo, out, mods=plan)
    assert "mod_laps_main.c" in chosen and chosen["race_update.c"] == out / "src" / "race_update.c"
    built = {p.name: p.read_text() for p in (out / "src").glob("*.c")}
    assert "void mod_original_race_update(void) {" in built["race_update.c"] and "    each_frame();" in built["race_update.c"]
    assert "mod_original_tokenize" in built["tokenize.c"] and 'RECOMP_PATCH void tokenize' in built["mod_laps_main.c"]
    assert (out / "include" / "modding.h").read_text() == api.NATIVE_HEADER
    plain = tmp_path / "plain"
    build.gather(repo, plain)  # without mods: the game as it was made, and no mod file left behind
    assert "mod_original" not in (plain / "src" / "race_update.c").read_text() and not (plain / "src" / "mod_laps_main.c").exists()
    assert build.build_folder(mods=True) == build.MODS_FOLDER != build.build_folder()


def test_the_tab_its_pane_and_its_script_are_in_the_page():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert '<a data-ptab="modding">Modding</a>' in html and 'data-pane="modding"' in html
    assert '<script defer src="/assets/js/modding.js"></script>' in html
    assert '"modding"' in (STATIC / "js/base.js").read_text(encoding="utf-8").split("const TABS = ", 1)[1].split(";", 1)[0]
    assert 'if (tab === "modding") loadMods(S.slug);' in (STATIC / "js/project.js").read_text(encoding="utf-8")
    script = (STATIC / "js/modding.js").read_text(encoding="utf-8")
    ids = set(re.findall(r'\$\("(\w+)"\)', script))
    assert ids and all(f'id="{i}"' in html for i in ids), sorted(i for i in ids if f'id="{i}"' not in html)


@pytest.mark.skipif(NODE is None, reason="needs node to run the GUI scripts")
def test_the_tab_acknowledges_clicks_at_once_and_drops_answers_for_another_project():
    subprocess.run([NODE, str(Path(__file__).with_name("gui_modding.js"))], check=True, capture_output=True, text=True, timeout=60)
