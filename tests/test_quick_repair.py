"""quick_repair.py: one module compiled alone over a prebuilt library, and the waiting pull requests built once together.

Every full build of the repair library takes 10 to 20 CPU-minutes, and hundreds of repairs waited for one. The tests run
against a tiny library with the same shape (module table, dispatch, registry of REPAIR_META) and a stand-in for `gh`.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / ".claude/skills/match-function/scripts/quick_repair.py"
spec = importlib.util.spec_from_file_location("quick_repair", SCRIPT)
quick = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quick)

pytestmark = pytest.mark.skipif(not (shutil.which("git") and shutil.which("bash")), reason="needs git and bash")
needs_cargo = pytest.mark.skipif(not shutil.which("cargo"), reason="needs cargo")

BUILD_RS = '''use std::{env, fs, path::PathBuf};
fn main() {
    let manifest = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let folder = manifest.join("src").join("modules");
    println!("cargo:rerun-if-changed=src/modules");
    let mut names: Vec<String> = fs::read_dir(&folder).unwrap().map(|e| e.unwrap().path().file_stem().unwrap().to_str().unwrap().to_string())
        .filter(|n| !matches!(n.as_str(), "mod" | "fmt" | "helpers")).collect();
    names.sort();
    let mut out = String::new();
    let engine = fs::read_to_string(manifest.join("engine/modules.rs")).unwrap();
    for n in &names {
        if engine.contains(&format!("pub mod {n};")) { out.push_str(&format!("pub use decomprepair_engine::modules::{n};\\n")); continue; }
        out.push_str(&format!("#[path = \\"{}/{n}.rs\\"]\\npub mod {n};\\n", folder.display()));
    }
    out.push_str("pub fn rust_only_repairs() -> &'static [&'static RustRepairMeta] { &[\\n");
    for n in &names { if fs::read_to_string(folder.join(format!("{n}.rs"))).unwrap().contains("REPAIR_META:") { out.push_str(&format!("&{n}::REPAIR_META,\\n")); } }
    out.push_str("] }\\npub fn dispatch(name: &str, args: &[&str]) -> Option<String> { match name.split_once('.')?.0 {\\n");
    for n in &names { if fs::read_to_string(folder.join(format!("{n}.rs"))).unwrap().contains("pub fn dispatch") { out.push_str(&format!("\\"{n}\\" => {n}::dispatch(name, args),\\n")); } }
    out.push_str("_ => None } }\\n");
    fs::write(out_dir.join("modules_generated.rs"), out).expect("write modules_generated.rs");
}
'''

ENGINE_BUILD_RS = '''use std::{env, fs, path::PathBuf};
fn main() {
    let rules = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).parent().expect("the library's folder").join("rules");
    fs::write(PathBuf::from(env::var("OUT_DIR").unwrap()).join("rules_generated.rs"), format!("pub const RULES: &str = {rules:?};")).unwrap();
}
'''


def module(name, answer, body=""):
    return (f'use super::RustRepairMeta;\n{body}\npub const REPAIR_META: RustRepairMeta = RustRepairMeta {{ module: "{name}" }};\n'
            f"pub fn dispatch(_name: &str, _args: &[&str]) -> Option<String> {{ Some({answer}.to_string()) }}\n"
            f'#[cfg(test)]\nmod tests {{\n    #[test]\n    fn {name}_answers() {{ assert!(super::dispatch(super::super::fmt::wire(), &[]).is_some()); }}\n}}\n')


FILES = {
    "Cargo.toml": '[package]\nname = "decomprepair-core"\nversion = "0.6.1"\nedition = "2021"\n\n[lib]\nname = "decomprepair_core"\n'
                  'crate-type = ["rlib", "cdylib"]\n\n[workspace]\nmembers = ["engine"]\ndefault-members = [".", "engine"]\n\n'
                  '[dependencies]\ndecomprepair-engine = { path = "engine" }\n',
    "engine/Cargo.toml": '[package]\nname = "decomprepair-engine"\nversion = "0.0.0"\nedition = "2021"\n\n[lib]\nname = "decomprepair_engine"\n'
                         'path = "lib.rs"\n\n[[bin]]\nname = "decomprepair-rules"\npath = "main.rs"\n',
    "engine/build.rs": ENGINE_BUILD_RS,
    "engine/lib.rs": '#[path = "../src/rule_files.rs"]\npub mod rule_files;\npub mod modules;\n',
    "engine/modules.rs": '#[path = "../src/modules/fmt.rs"]\npub mod fmt;\n#[path = "../src/modules/rules.rs"]\npub mod rules;\n'
                         '#[path = "../src/modules/helpers.rs"]\nmod helpers;\npub use helpers::RustRepairMeta;\n',
    "engine/main.rs": 'fn main() { println!("{}", decomprepair_engine::rule_files::answer()); }\n',
    ".gitignore": "target\nCargo.lock\n",
    "build.rs": BUILD_RS,
    "rules/a.json": "{}\n",
    "src/lib.rs": 'pub use decomprepair_engine::rule_files;\npub mod modules;\nmod search;\npub fn ask(name: &str) -> String { modules::dispatch(name, &[]).unwrap_or("none".into()) }\n',
    "src/search.rs": "pub fn run() -> u32 { crate::modules::core_text::size() }\n",
    "src/rule_files.rs": 'include!(concat!(env!("OUT_DIR"), "/rules_generated.rs"));\npub fn answer() -> &\'static str { crate::modules::rules::word() }\n',
    "src/modules/rules.rs": 'pub fn word() -> &\'static str { "old engine" }\n',
    "src/modules/mod.rs": 'pub use decomprepair_engine::modules::{fmt, RustRepairMeta};\ninclude!(concat!(env!("OUT_DIR"), "/modules_generated.rs"));\n',
    "src/modules/fmt.rs": "pub fn wire() -> &'static str { \"wire\" }\n",
    "src/modules/helpers.rs": "pub struct RustRepairMeta { pub module: &'static str }\n",
    "src/modules/core_text.rs": "pub fn size() -> u32 { 1 }\n",
    "src/modules/shared.rs": 'pub(super) fn word() -> &\'static str { "old word" }\n',
    "src/modules/alpha.rs": module("alpha", '"alpha one"'),
    "src/modules/speaker.rs": module("speaker", "super::shared::word()"),
    "src/bin/decomprepair.rs": '''use decomprepair_core::{ask, modules};
fn main() {
    let name = std::env::args().nth(1).unwrap();
    if name == "list" { for m in modules::rust_only_repairs() { println!("{}", m.module); } return; }
    println!("{}", ask(&name));
}
''',
    **{f"{'engine/' if name == 'rule_files' else ''}tests/{name}.rs": "#[test]\nfn passes() {}\n" for name in quick.BATCH_TESTS},
}
FAKE_GH = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home = Path(os.environ["FAKE_GH"])
if sys.argv[1:3] == ["pr", "list"]:
    print(json.dumps([] if "--head" in sys.argv else json.loads((home / "pulls.json").read_text())))
elif sys.argv[1:3] == ["pr", "merge"]:
    with open(home / "merged", "a") as out:
        out.write(f"{sys.argv[3]} {sys.argv[sys.argv.index('--match-head-commit') + 1]}\\n")
'''


def git(where, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(where), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A remote with the tiny library, and an empty slots folder."""
    remote = tmp_path / "remote"
    for name, text in FILES.items():
        path = remote / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(tmp_path, "init", "-q", "-b", "main", str(remote))
    git(remote, "add", ".")
    git(remote, "commit", "-qm", "init")
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "gh").write_text(FAKE_GH)
    (fake / "gh").chmod(0o755)
    for name, value in {"DECOMP_REPAIR_SLOTS": tmp_path / "slots", "DECOMP_REPAIR_TOKENS": tmp_path / "tokens", "FAKE_GH": tmp_path,
                        "DECOMP_REPAIR_REMOTE": remote, "DECOMP_REPAIR_BOOT_EPOCH": 1, "DECOMP_REPAIR_NO_GH": 1, "DECOMP_REPAIR_WAIT": 0,
                        "DECOMP_REPAIR_NICE": 0, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "GIT_AUTHOR_NAME": "t",
                        "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}.items():
        monkeypatch.setenv(name, str(value))
    return tmp_path


def run(*args, code=0):
    done = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    assert done.returncode == code, done.stdout + done.stderr
    return done.stdout.strip() if code == 0 else done.stderr


def pull(world, number, files, **facts):
    """A pull request of the remote that writes `files`."""
    remote = world / "remote"
    git(remote, "checkout", "-q", "-b", f"feat/{number}", "main")
    for name, text in files.items():
        (remote / name).write_text(text)
    git(remote, "add", ".")
    git(remote, "commit", "-qm", f"change {number}")
    head = git(remote, "rev-parse", "HEAD")
    git(remote, "update-ref", f"refs/pull/{number}/head", head)
    git(remote, "checkout", "-q", "main")
    return {"number": number, "title": f"change {number}", "headRefOid": head, "createdAt": "2026-01-01T00:00:00Z", "isDraft": False,
            "isCrossRepository": False, **facts}


@needs_cargo
def test_a_changed_module_answers_through_the_prebuilt_library(world):
    assert "quick_repair.py base" in run("new", "feat/none", code=1)
    run("base")
    tree = Path(run("new", "feat/x"))
    assert "changes no module" in run("build", tree, code=1)
    (tree / "src/modules/alpha.rs").write_text(module("alpha", '"alpha two"'))
    (tree / "src/modules/beta.rs").write_text(module("beta", '"beta"'))
    (tree / "src/modules/shared.rs").write_text(FILES["src/modules/shared.rs"].replace("old", "new"))
    tool = run("build", tree)

    def ask(name):
        return subprocess.run([tool, name], capture_output=True, text=True, check=True).stdout.strip()
    # an edited module, a new one, and one nobody edited that uses an edited one (through a pub(super) function)
    assert [ask(f"{name}.variants") for name in ("alpha", "beta", "speaker")] == ["alpha two", "beta", "new word"]
    assert sorted(ask("list").split()) == ["alpha", "beta", "speaker"]  # each once

    (tree / "src/modules/beta.rs").write_text(module("beta", '"beta"').replace("is_some()", "is_none()"))
    assert "a unit test fails" in run("build", tree, code=1)
    (tree / "src/modules/beta.rs").write_text("pub fn broken( {}\n")
    assert "does not compile" in run("build", tree, code=1)

    git(tree, "add", "-A")
    git(tree, "reset", "-q", "--hard")
    (tree / "src/modules/rules.rs").write_text(FILES["src/modules/rules.rs"].replace("old", "new"))
    engine = run("build", tree)  # the rule engine's own crate, by cargo
    assert subprocess.run([engine], capture_output=True, text=True, check=True).stdout.strip() == "new engine"
    assert subprocess.run(["cargo", "build"], cwd=tree, capture_output=True).returncode  # never the library, in a quick worktree
    (tree / "src/modules/alpha.rs").write_text(module("alpha", '"alpha two"'))
    assert "Build it in a slot" in run("build", tree, code=1)

    assert "still has work in it" in run("drop", tree, code=1)
    git(tree, "reset", "-q", "--hard")
    run("drop", tree)
    assert not tree.exists()


def test_a_change_the_library_itself_sees_is_sent_to_a_slot(world):
    remote = world / "remote"
    base = git(remote, "rev-parse", "HEAD")
    for name in ("src/search.rs", "src/modules/core_text.rs", "src/modules/fmt.rs"):
        (remote / name).write_text(FILES[name] + "// changed\n")
        with pytest.raises(SystemExit, match="warm_repair.sh claim"):
            quick.changed_modules(remote, base)
        git(remote, "checkout", "-q", "--", ".")
    (remote / "src/modules/shared.rs").write_text("// changed\n")
    assert quick.changed_modules(remote, base) == {"shared", "speaker"}


@needs_cargo
def test_a_batch_builds_the_waiting_pull_requests_once_and_merges_what_it_built(world):
    pulls = [pull(world, 1, {"src/modules/beta.rs": module("beta", '"beta"')}),
             pull(world, 2, {"src/modules/gamma.rs": module("gamma", '"gamma"')}),
             pull(world, 3, {"src/modules/beta.rs": module("beta", '"another beta"')}),  # conflicts with 1
             pull(world, 4, {"src/modules/delta.rs": "broken"}, isDraft=True),
             pull(world, 5, {"src/modules/delta.rs": "broken"}, isCrossRepository=True)]
    (world / "pulls.json").write_text(json.dumps(pulls))
    out = subprocess.run([sys.executable, str(SCRIPT), "batch"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "left out #3" in out.stderr
    assert (world / "merged").read_text().splitlines() == [f"{n} {pulls[n - 1]['headRefOid']}" for n in (1, 2)]
    listed = subprocess.run(["bash", str(SCRIPT.parent / "warm_repair.sh"), "list"], capture_output=True, text=True).stdout
    assert "1/dr: free" in listed and "waiting" not in listed


@needs_cargo
def test_a_batch_that_does_not_build_merges_nothing_and_gives_its_slot_back(world):
    (world / "pulls.json").write_text(json.dumps([pull(world, 1, {"src/modules/beta.rs": "pub fn broken( {}\n"})]))
    assert "nothing was merged" in run("batch", code=1)
    assert not (world / "merged").exists()
    assert "1/dr: free" in subprocess.run(["bash", str(SCRIPT.parent / "warm_repair.sh"), "list"], capture_output=True, text=True).stdout
    assert "0 pull request(s)" in run("batch", "--without", 1, code=quick.NOT_YET)


@needs_cargo
def test_a_batch_runs_the_scan_that_stops_the_librarys_releases(world):
    """tests/address_of.rs reads every module's source, and only the release ran it: decomp-repair #6290 was merged by a
    batch with a bare `&`, and no release could be made until somebody read why (2026-12-26)."""
    (world / "pulls.json").write_text(json.dumps([pull(world, 1, {
        "src/modules/beta.rs": module("beta", '"beta"'),
        "tests/address_of.rs": '#[test]\nfn no_bare_ampersand() { panic!("beta.rs:1") }\n'})]))
    assert "nothing was merged" in run("batch", code=1)
    assert not (world / "merged").exists()


@needs_cargo
@pytest.mark.parametrize("target", ["registry_rules", "converted_rules"])
@pytest.mark.parametrize(("changed", "merges"), [({"rules/b.json": "{}\n"}, False), ({"src/modules/rules.rs": 'pub fn word() -> &\'static str { "new" }\n'}, False),
                                              ({"src/modules/beta.rs": module("beta", '"beta"')}, True)])
def test_a_batch_that_touches_rules_or_their_engine_runs_the_shipped_rules(world, changed, merges, target):
    """decomp-repair's engine changes were merged without tests/registry_rules.rs, one rule lost its child and every
    release failed; then a rule's guard did the same to tests/converted_rules.rs (2026-12-30). The target here names a
    rule and always fails, so only a batch that runs it merges nothing."""
    (world / "pulls.json").write_text(json.dumps([pull(world, 1, {
        **changed, f"tests/{target}.rs": '#[test]\nfn a_rule_makes_its_child() { panic!("no child from rule:b") }\n'})]))
    run("batch", "--now", code=0 if merges else 1)
    assert (world / "merged").exists() == merges


def test_the_targets_that_run_shipped_rules_are_found_in_their_text(tmp_path):
    for name, text in {"converted_rules": 'format!("rule:{}", x)', "propose": "registry::run", "shapes": 'join("rules/a.json")',
                       "search": "use decomprepair_core::search;", quick.BATCH_TESTS[0]: "registry::run"}.items():
        (tmp_path / "tests").mkdir(exist_ok=True)
        (tmp_path / "tests" / f"{name}.rs").write_text(text)
    assert quick.rule_tests(tmp_path) == ("converted_rules", "propose", "shapes")


def test_a_batch_waits_for_company_but_not_forever():
    at = quick.calendar.timegm((2026, 1, 1, 0, 0, 0))
    one = {"createdAt": "2026-01-01T00:00:00Z"}
    assert not quick.ready([one], at + 60)
    assert quick.ready([one] * quick.BATCH_SIZE, at + 60)
    assert quick.ready([one], at + quick.BATCH_WAIT)


def test_a_worktree_from_before_the_engine_crate_has_no_engine_files(tmp_path):
    assert quick.engine_files(tmp_path) == set()
