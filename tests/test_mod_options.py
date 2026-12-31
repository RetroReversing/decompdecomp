"""A mod's options (docs/MODDING.md, "Options"): declared as N64Recomp's manifest has them, read with its functions, and
changed by a player without a build: in the Modding tab, in the port's page and window menu, or in their file."""

import io
import json
import shutil
import subprocess
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from decompnet import toolchains
from decompnet.app import mod_agents
from decompnet.app import mods as app_mods
from decompnet.consoles import get
from decompnet.mods import api, native, options, store
from decompnet.mods import manifest as manifests
from decompnet.network import NetworkError

from .test_mod_specs import Session, helper
from .test_mods import CC, GAME, NRM_HEADER, _nrm_tools, applied, nrm_inputs, project

KIT = Path(__file__).resolve().parents[1] / "src/decompnet/consoles/n64/port_wasm"
DECLARED = r'''
[[manifest.config_options]]
id = "aspect"
name = "Picture shape"
description = "How wide the \"picture\" is."
type = "Enum"
options = ["16:9", "21:9", "Ünïcode"]
default = "21:9"

[[manifest.config_options]]
id = "wide"
name = "Wide picture"
type = "Bool"
default = true
hidden_from = { id = "aspect", matches = ["21:9"] }

[[manifest.config_options]]
id = "speed"
name = "Speed"
type = "Number"
min = 0.5
max = 10
step = 0.5
precision = 1
default = 3

[[manifest.config_options]]
id = "greeting"
name = "Greeting"
type = "String"
default = "hé?\"\\"
'''
MOD = '''#include "modding.h"
#include "recompconfig.h"
#include "common.h"

RECOMP_PATCH s32 speed_get(void) {
    char *text = recomp_get_config_string("greeting");
    gHeard = text ? text[0] : -1;
    recomp_free_config_string(text);
    gHookArgs = (s32)(recomp_get_config_u32("aspect") * 10 + recomp_get_config_u32("wide"));
    return (s32)(recomp_get_config_double("speed") * 2);
}
'''


def declared():
    return manifests.parse_options(DECLARED)


def test_options_are_written_as_n64recomps_manifest_has_them_and_read_back():
    made = manifests.Manifest(id="fast", display_name="Fast", options=declared())
    text = made.text()
    assert manifests.parse(text) == made and manifests.parse(text).text() == text
    assert text.index("[inputs]") < text.index("[[manifest.config_options]]")
    assert 'matches = ["21:9"]' in text.replace('"matches"', "matches")  # what only a menu reads is kept
    aspect, wide, speed, greeting = made.options
    assert (aspect.default, wide.default, speed.default, greeting.default) == ("21:9", True, 3, 'hé?"\\')
    # a choice is looked up whatever its case, as the runtime does
    assert manifests.parse_options('[[manifest.config_options]]\nid="a"\nname="A"\ntype="Enum"\noptions=["On","Off"]\ndefault="off"\n')[0].default == "Off"


@pytest.mark.parametrize("change, said", [
    (('type = "Bool"', 'type = "Switch"'), "its type is Bool, Enum, Number or String"),
    (('default = "21:9"', 'default = "4:3"'), "its default is one of its choices"),
    (("default = 3", "default = 30"), "between its min and max"),
    (("min = 0.5\n", ""), "a Number needs min"),
    (('id = "wide"', 'id = "speed"'), "Two options are called speed"),
    (('id = "wide"', 'id = "a/b=c"'), "an id is up to 63"),
    (('name = "Speed"\n', ""), "it needs a name"),
    (("precision = 1", "decimals = 1"), "decimals isn't one of an option's keys"),
    (("[[manifest.config_options]]\nid = \"aspect\"", "[manifest]\nid = \"aspect\""), "."),
    (("default = true", "default = tru"), "aren't valid TOML"),
])
def test_a_wrong_option_is_refused_with_what_to_fix(change, said):
    assert change[0] in DECLARED
    with pytest.raises(NetworkError, match=said):
        manifests.parse_options(DECLARED.replace(*change, 1))


def test_a_mods_source_is_checked_against_what_it_declares():
    reads = 'int f(void) { // recomp_get_config_u32("in_a_comment")\n return recomp_get_config_u32("missing")' \
            ' + (int)recomp_get_config_double("greeting") + recomp_get_config_u32("speed") + !recomp_get_config_string("wide"); }\n'
    found = api.option_problems(reads, declared())
    assert len(found) == 3 and found[0].startswith("line 2: it reads the option 'missing', which the mod doesn't declare")
    assert "greeting is a String: read it with recomp_get_config_string" in found[1]
    assert "wide is a Bool: read it with recomp_get_config_u32" in found[2]
    out = applied([native.Mod("fast", {"main.c": MOD})])  # none declared: the mod is left out whole, and says why
    assert out.applied == [] and any("aspect" in p for p in out.problems["fast"])


def test_a_players_values_are_kept_outside_the_mod_through_an_update(tmp_path):
    net, root = project(tmp_path)
    app_mods.create(net, "game", {"id": "fast"})
    app_mods.save(net, "game", {"id": "fast", "options": DECLARED})
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "main.c", "text": MOD})
    now = lambda: {o["id"]: o["value"] for o in app_mods.status(net, "game")["mods"][0]["options"]}  # noqa: E731
    assert now() == {"aspect": "21:9", "wide": True, "speed": 3, "greeting": 'hé?"\\'}
    for option, value in {"aspect": "Ünïcode", "wide": False, "speed": 4, "greeting": "yo = 1"}.items():
        said = app_mods.set_option(net, "game", {"id": "fast", "option": option, "value": value})
    chosen = {"aspect": "Ünïcode", "wide": False, "speed": 4, "greeting": "yo = 1"}
    assert {o["id"]: o["value"] for o in said["options"]} == chosen == now()
    file = root / "mods" / options.VALUES
    assert "fast/speed=4\n" in file.read_text(encoding="utf-8")
    for option, value in {"aspect": "4:3", "wide": 1, "speed": 4.2, "greeting": "two\nlines"}.items():
        with pytest.raises(NetworkError):
            app_mods.set_option(net, "game", {"id": "fast", "option": option, "value": value})
    with pytest.raises(NetworkError, match="no option called"):
        app_mods.set_option(net, "game", {"id": "fast", "option": "gone", "value": 1})
    # saving the details keeps the options, and an update (delete and import) keeps the player's values
    details = app_mods.detail(net, "game", "fast")
    assert manifests.parse_options(details["options"]) == declared()
    app_mods.save(net, "game", {"id": "fast", "manifest": {**details["manifest"], "version": "1.1.0"}})
    assert now() == chosen
    shutil.rmtree(root / "mods" / "fast")
    app_mods.create(net, "game", {"id": "fast"})
    assert now() == {}
    app_mods.save(net, "game", {"id": "fast", "options": DECLARED.replace("max = 10", "max = 3.5")})
    assert now() == {**chosen, "speed": 3}  # what the new version no longer takes is its default
    assert "fast/speed=4\n" in file.read_text(encoding="utf-8")  # and stays, for a version that takes it again
    file.write_text(file.read_text(encoding="utf-8") + "fast/aspect=nonsense\nfast/wide=maybe\n", encoding="utf-8")
    assert now()["aspect"] == "21:9" and now()["wide"] is True
    app_mods.set_option(net, "game", {"id": "fast", "option": "greeting", "value": None})  # back to the mod's own
    assert now()["greeting"] == 'hé?"\\' and "greeting" not in file.read_text(encoding="utf-8")
    assert [r["id"] for r in app_mods.status(net, "game")["mods"]] == ["fast"]  # the file is no mod


def test_a_helper_declares_its_mods_options_and_the_brief_shows_them(tmp_path, monkeypatch):
    net, root = project(tmp_path)
    monkeypatch.setattr(app_mods, "compiles", lambda net, proj, mod_id: None)
    app_mods.create(net, "game", {"id": "fast", "spec": "Go fast."})
    me = helper(net)
    mod_agents.bind(net, Session(), me)
    with pytest.raises(NetworkError, match="Claim this mod first"):
        mod_agents.guard(net, me, "game", "write_mod_options", {"mod": "fast"})
    assert "Its options now" not in mod_agents.claim(net, me, "game")
    wrong = mod_agents.write(net, me, "game", "fast", "main.c", MOD)
    assert "which the mod doesn't declare" in wrong
    with pytest.raises(NetworkError, match="its type is"):
        mod_agents.declare(net, me, "game", "fast", DECLARED.replace('"Bool"', '"Switch"'))
    said = mod_agents.declare(net, me, "game", "fast", DECLARED)
    assert said.startswith("Set fast's options.\n") and "Checks pass" in said
    assert "Its options now" in mod_agents.claim(net, me, "game", "fast")
    assert store.read(root / "mods", "fast")["manifest"].options == declared()
    guide = (Path(mod_agents.__file__).parent / "guide" / "mods.md").read_text(encoding="utf-8")
    assert "write_mod_options" in guide and "[[manifest.config_options]]" in guide and "recompconfig.h" in guide


def _program(tmp_path, out, main):
    files = {**GAME, **out.sources, **out.headers, "main.c": main,
             "common.h": "typedef int s32;\nextern s32 gScore, gHookArgs, gHeard;\ns32 score_add(s32, s32);\ns32 speed_get(void);\nvoid tick(void);\n"}
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return [str(tmp_path / n) for n in files if n.endswith(".c")]


@pytest.mark.skipif(CC is None, reason="needs a C compiler")
def test_exported_source_reads_the_defaults_until_the_build_sets_an_option(tmp_path):
    out = applied([native.Mod("fast", {"main.c": MOD}, options=declared())])
    assert out.problems == {} and out.sources["mod_fast_main.c"].endswith(MOD) and options.HEADER in out.headers
    sources = _program(tmp_path, out, r'''#include <stdio.h>
#include "common.h"
s32 gScore, gHookArgs, gHeard;
int decomp_mod_option_set(const char *mod, const char *id, double number, const char *text);
int main(void) {
    printf("%d %d %d\n", speed_get(), gHookArgs, gHeard & 255);
    int ok = decomp_mod_option_set("fast", "speed", 4.5, 0) + decomp_mod_option_set("fast", "aspect", 0, 0)
           + decomp_mod_option_set("fast", "greeting", 0, "yo") + decomp_mod_option_set("fast", "none", 0, 0)
           + decomp_mod_option_set("other", "speed", 0, 0);
    printf("%d %d %d %d\n", ok, speed_get(), gHookArgs, gHeard);
    return 0;
}
''')
    subprocess.run([CC, "-I", str(tmp_path), *sources, "-o", str(tmp_path / "game")], check=True, capture_output=True, timeout=120)
    ran = subprocess.run([str(tmp_path / "game")], capture_output=True, text=True, timeout=30)
    assert ran.stdout.split() == ["6", "11", "104", "3", "9", "1", "121"]


HOST_MAIN = r'''#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "mod_options.h"
#include "common.h"
s32 gScore, gHookArgs, gHeard;
/* the host's side takes addresses in the game's memory: here a small one, that each call is copied through */
static uint8_t memory[4096];
uint8_t *port_memory(void) { return memory; }
double w2c_env_decomp_mod_option_number(void *e, uint32_t key, double fallback);
uint32_t w2c_env_decomp_mod_option_text(void *e, uint32_t key, uint32_t out, uint32_t size);
double decomp_mod_option_number(const char *key, double fallback) {
    strcpy((char *)memory + 16, key);
    return w2c_env_decomp_mod_option_number(0, 16, fallback);
}
int decomp_mod_option_text(const char *key, char *out, int size) {
    strcpy((char *)memory + 16, key);
    int found = (int)w2c_env_decomp_mod_option_text(0, 16, 1024, (uint32_t)size);
    if (found) strcpy(out, (char *)memory + 1024);
    return found;
}
static void show(void) { int speed = speed_get(); printf("%d %d %d\n", speed, gHookArgs, gHeard & 255); fflush(stdout); }
int main(int argc, char **argv) {
    char line[64], mod[32], name[32], value[32];
    size_t size;
    (void)argc; (void)argv;
    show();
    while (fgets(line, sizeof line, stdin)) { /* the test changes the file, then asks again */
        int i = 0, by = 0;
        if (sscanf(line, "step %d %d", &i, &by) == 2) port_mod_option_step(i, by);
        else if (sscanf(line, "reset %d", &i) == 1) port_mod_option_reset(i);
        else if (sscanf(line, "choose %d", &i) == 1) { line[strcspn(line, "\n")] = 0; printf("%d\n", port_mod_option_choose(i, line + 9)); }
        else if (sscanf(line, "row %d", &i) == 1) {
            printf("%d ", port_mod_option(i, mod, sizeof mod, name, sizeof name, value, sizeof value));
            printf("%s|%s|%s\n", mod, name, value);
        } else if (!strncmp(line, "json", 4)) puts(port_mod_options_json(&size));
        else { usleep(300000); show(); }
        fflush(stdout);
    }
    return 0;
}
'''


@pytest.mark.skipif(CC is None or sys.platform == "win32", reason="needs a C compiler, not Windows")
def test_a_running_game_reads_a_changed_option_without_a_build(tmp_path):
    """The port's host side (mod_options.c) under the mod's own C: the file the tab writes changes what the running
    program does, a value it can't take is the default, and what its menus change is kept in the same file."""
    net, root = project(tmp_path)
    app_mods.create(net, "game", {"id": "fast", "display_name": "Fast"})
    app_mods.save(net, "game", {"id": "fast", "options": DECLARED})
    app_mods.save(net, "game", {"id": "fast", "folder": "src", "name": "main.c", "text": MOD})
    app_mods.enable(net, "game", "fast", True)
    work = tmp_path / "work"
    work.mkdir()
    env = app_mods.option_environment(net, "game", work)
    out = native.apply([native.Mod("fast", {"main.c": MOD}, options=declared())], text_of=GAME.get, host=True,
                       file_of=lambda n: f"{n}.c" if f"{n}.c" in GAME else None)
    sources = _program(work, out, HOST_MAIN)
    done = subprocess.run([CC, "-Wno-incompatible-library-redeclaration", "-I", str(work), "-I", str(KIT), *sources,
                           str(KIT / "mod_options.c"), "-lm", "-lpthread", "-o", str(work / "game")],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    game = subprocess.Popen([str(work / "game")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                            encoding="utf-8", env={**env, "PATH": "/usr/bin:/bin"})

    def ask(what):
        game.stdin.write(what + "\n")
        game.stdin.flush()
        return game.stdout.readline().strip()

    def tell(what):
        game.stdin.write(what + "\n")

    choose = lambda option, value: app_mods.set_option(net, "game", {"id": "fast", "option": option, "value": value})  # noqa: E731
    now = lambda: {o["id"]: o["value"] for o in app_mods.status(net, "game")["mods"][0]["options"]}  # noqa: E731
    try:
        assert game.stdout.readline().split() == ["6", "11", "104"]  # the mod's defaults: no file yet
        choose("speed", 7.5)
        choose("aspect", "Ünïcode")
        choose("wide", False)
        choose("greeting", "yo")
        assert ask("show").split() == ["15", "20", "121"]
        file = Path(env["PORT_MOD_VALUES"])
        file.write_text(file.read_text(encoding="utf-8") + "other/kept=1\nfast/speed=99\nfast/aspect=4:3\n", encoding="utf-8")
        assert ask("show").split() == ["6", "10", "121"]
        # the port's menus: the next choice (round past the last), a number by its step and never past its end
        tell("step 0 1")
        assert ask("row 0") == "1 Fast|Picture shape|Ünïcode" and now()["aspect"] == "Ünïcode"
        tell("step 0 1")
        tell("step 2 -1")
        tell("step 1 1")
        tell("step 3 1")  # a text has no next
        assert ask("row 2") == "1 Fast|Speed|2.5" and ask("row 1") == "1 Fast|Wide picture|On"
        assert ask("show").split() == ["5", "1", "121"]
        assert now() == {"aspect": "16:9", "wide": True, "speed": 2.5, "greeting": "yo"}
        assert ask("choose 2 9.9") == "0" and ask("choose 3 = a b") == "1" and now()["greeting"] == "= a b"
        assert ask("row 4").startswith("0")
        listed = json.loads(ask("json"))
        assert [(o["name"], o["type"], o["value"]) for o in listed] == [
            ("Picture shape", "Enum", "16:9"), ("Wide picture", "Bool", "true"), ("Speed", "Number", "2.5"), ("Greeting", "String", "= a b")]
        assert listed[0]["choices"] == ["16:9", "21:9", "Ünïcode"] and listed[0]["about"] == 'How wide the "picture" is.'
        tell("reset 2")
        assert ask("row 2").endswith("|3.0") and now()["speed"] == 3
        assert "other/kept=1" in file.read_text(encoding="utf-8")
    finally:
        game.stdin.close()
        game.wait(timeout=30)
        game.stdout.close()


@pytest.mark.skipif(CC is None, reason="needs a C compiler")
def test_the_windows_menu_lists_the_mods_options_before_the_games_own_rows(tmp_path):
    main = tmp_path / "main.c"
    main.write_text(r'''#include "%s"
#include <assert.h>
static int stepped[8];
static int count(void) { return 2; }
static int row(int i, char *s, size_t sn, char *l, size_t ln, char *v, size_t vn) {
    snprintf(s, sn, "Fast"); snprintf(l, ln, "Option %%d", i); snprintf(v, vn, "%%d", stepped[i]); return 1;
}
static void step(int i, int by) { stepped[i] += by; }
int main(void) {
    static PsRow plain[PS_MAX_ROWS], rows[PS_MAX_ROWS];
    char title[32];
    int before = ps_rows(plain, PS_MAX_ROWS, title, sizeof title);
    ps_extra.count = count; ps_extra.row = row; ps_extra.step = step;
    int now = ps_rows(rows, PS_MAX_ROWS, title, sizeof title);
    assert(before == PS_ROWS && now == before + 2);
    int first = 0;
    while (strcmp(rows[first].label, "Option 0")) first++;
    assert(!strcmp(rows[first].heading, "Fast") && !rows[first + 1].heading[0] && !strcmp(rows[first + 1].label, "Option 1"));
    assert(!strcmp(rows[now - 1].label, plain[before - 1].label) && rows[first + 2].heading[0]);
    port_menu.open = 1; port_menu.row = first + 1; port_menu.changed = 0;
    ps_input(PS_RIGHT); ps_input(PS_RIGHT); ps_input(PS_LEFT);
    assert(stepped[1] == 1 && !stepped[0] && !port_menu.changed); /* no setting of the window's changed */
    port_menu.row = 0; ps_input(PS_UP);
    assert(port_menu.row == now - 1 && ps_input(PS_ACCEPT) == PS_QUIT);
    static uint8_t rgba[640 * 480 * 4];
    ps_draw(rgba, 640, 480);
    assert(ps_panel.h > 0 && ps_panel.h <= 480);
    return 0;
}
''' % (KIT / "window" / "settings.h"))
    done = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-o",
                           str(tmp_path / "menu"), str(main)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert subprocess.run([str(tmp_path / "menu")], timeout=30).returncode == 0


def _zig():
    return toolchains.binary("zig") if toolchains.installed("zig") and toolchains.binary("zig").is_file() else None


@pytest.mark.skipif(_zig() is None, reason="needs the pinned zig (Compilers & tools)")
def test_the_same_source_compiles_and_links_as_the_recompilers_mod(tmp_path, monkeypatch):
    """Up to RecompModTool: the getters are the runtime's imports, from the template's recompconfig.h. The tool is
    stood in for (its own test needs it installed), and is handed the manifest with its options."""
    recomp, seen = get("n64").recomp_mods, {}
    run = recomp._run

    def ran(argv, cwd, env, what):
        if what != "RecompModTool":
            return run(argv, cwd, env, what)
        seen["manifest"], seen["elf"] = (cwd / "mod.toml").read_text(encoding="utf-8"), (cwd / "build/mod.elf").read_bytes()
        for name in recomp.PACKED:
            (cwd / "out" / name).write_bytes(b"x")
        return ""

    monkeypatch.setattr(recomp, "_run", ran)
    header = "typedef int s32;\nextern s32 gScore, gHookArgs, gHeard;\ns32 speed_get(void);\n"
    own = 's32 gHookArgs, gHeard;\n'  # (the mod's own here, not the game's)
    recomp.build(manifests.Manifest(id="fast", options=declared()), {"main.c": MOD + own}, {}, symbols={}, game_header=header,
                 tools={"zig": _zig(), "recompmodtool": Path("tool")}, log=lambda *_: None)
    assert manifests.parse(seen["manifest"]).options == declared()
    assert b".recomp_import.*" in seen["elf"] and b"recomp_get_config_double" in seen["elf"]


@pytest.mark.skipif(_nrm_tools() is None, reason="needs the zig and recompmodtool tools")
def test_the_built_mod_carries_its_options():
    manifest, symbols = nrm_inputs()
    source = '#include "modding.h"\n#include "recompconfig.h"\nRECOMP_PATCH s32 speed_get(void) {\n    return recomp_get_config_u32("speed");\n}\n'
    _, data = get("n64").recomp_mods.build(replace(manifest, options=declared()), {"main.c": source}, {}, symbols=symbols,
                                           game_header=NRM_HEADER, tools=_nrm_tools(), log=lambda *_: None)
    listed = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("mod.json"))["config_schema"]["options"]
    assert [(o["id"], o["type"], o["default"]) for o in listed] == [(o.id, o.type, o.default) for o in declared()]


def test_the_store_lists_no_mod_for_the_values_file(tmp_path):
    options.choose(tmp_path, "gone", options.Option("a", "A", "Bool"), True)
    assert (tmp_path / options.VALUES).is_file() and list(store.ids(tmp_path)) == []
