#!/usr/bin/env python3
"""Build one decomp-repair change in seconds, and the finished ones together: one full build per batch of PRs.

The library is a crate of 3,400 modules (36 MB of Rust), so every build of it costs 10 to 20 CPU-minutes and 8 to 11 GB,
and four slots of builders did little but wait for those. Nearly every module is a leaf no other module uses, so a changed
one is compiled here as a small crate of its own against a library built once (the base), which looks a repair up in that
crate first. The rule engine is a small crate already (engine/), and a change to it is compiled and tested alone.
Neither takes a slot or a place in the queue. What it can't show is that the changes work together: `batch`
does that once for all the waiting pull requests, in a slot, and merges them when it passes.

    quick_repair.py new BRANCH        a worktree on the new BRANCH, at the commit the base was built from; prints its path
    quick_repair.py build DIR [TEST]  compile the modules DIR changed, run their unit tests (only those whose name holds
                                      TEST), and print the path of a `decomprepair` that has them (run, propose, registry);
                                      for a rule engine change, of a `decomprepair-rules` (check, list, run)
    quick_repair.py drop DIR          remove the worktree; refused while it has uncommitted or unpushed work
    quick_repair.py base              build the base again from origin/main: when there is none, or main has a shared module
                                      or engine change you need. A full compile: it waits for a compile token like any other
    quick_repair.py batch [--now] [--without N]...   build the open pull requests labelled `quick` together and merge them.
                                      Exits 75 while fewer than 5 wait and none for 2 hours (--now: don't wait for more),
                                      or while no slot is free (run it again: the place in the queue is kept)

Not for a change to both the engine and a module, nor to the rest of the library (search, registry...) or a module that uses: `build`
says so, and that change takes a slot (warm_repair.sh claim). Standard library only."""
import argparse
import calendar
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOT_YET = 75
BATCH_SIZE = 5
BATCH_WAIT = 2 * 3600
BASE_AGE = 12 * 3600  # a batch renews the base only when it is older than this and main's shared code moved
MOST_MODULES = 400  # changed modules and those that use them; more than this and a slot's incremental build is the better one
LABEL = "quick"
FIXED = {"mod", "fmt", "helpers"}
ENGINE = "decomprepair-engine"
# address_of only reads the modules' source, for a mistake the compiler can't see that stops every release
BATCH_TESTS = ("abs_idiom", "address_of", "golden", "registry", "registry_extra", "rule_files", "service")
# A batch that changes a rule, or the engine that reads them, also runs every target that runs the shipped rules (`rule_tests`,
# found in their text, never listed by name): an engine change once left one rule with no child, then a rule's guard did
# (converted_rules.rs, which the list added for the first did not name), and every release failed both times (2026-12-30)
RUNS_RULES = re.compile(r"\bregistry::|\brule:|\brules/")
RULE_PATHS = ("rules/", "engine/", "src/rule_files.rs", "src/modules/rules.rs")


def slots():
    return Path(os.environ.get("DECOMP_REPAIR_SLOTS") or Path.home() / ".cache" / "decomp-repair-slots")


def gh_repo():
    return os.environ.get("DECOMP_REPAIR_GH_REPO") or "RetroReversing/decomp-repair"


def say(*words):
    print(*words, file=sys.stderr, flush=True)


def git(where, *args, check=True):
    done = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    if check and done.returncode:
        sys.exit(f"git {' '.join(args[:3])} failed in {where}: {done.stderr.strip()}")
    return done.stdout.strip()


def warm(*args):
    return subprocess.run(["bash", str(HERE / "warm_repair.sh"), *args], stdout=subprocess.PIPE, text=True)


@contextlib.contextmanager
def locked(name):
    """One process at a time; None when another one has it."""
    slots().mkdir(parents=True, exist_ok=True)
    with open(slots() / f"{name}.lock", "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
            return
        yield handle


# --- which modules a change needs compiled ---

def uses(text):
    """The sibling modules a module's text names."""
    found = set(re.findall(r"\b(?:super|crate::modules)::(\w+)", text))
    for group in re.findall(r"\b(?:super|crate::modules)::\{([^;]*)\}", text):
        found.update(re.findall(r"\w+", group))
    return found


def with_users(changed, folder):
    """`changed` and every module that uses one of them, however indirectly: left in the base, those keep calling the old one."""
    users = {}
    for path in folder.glob("*.rs"):
        for name in uses(path.read_text()):
            users.setdefault(name, set()).add(path.stem)
    found, todo = set(changed), list(changed)
    while todo:
        for user in users.get(todo.pop(), set()) - found - FIXED:
            found.add(user)
            todo.append(user)
    return found


def engine_files(tree):
    """The files the rule engine's crate is made of: its own folder's, and those of src/ it lists. None before the crate."""
    if not (tree / "engine").is_dir():
        return set()
    listed = {path for name in ("lib.rs", "modules.rs") for path in re.findall(r'"\.\./(src/[^"]+)"', (tree / "engine" / name).read_text())}
    return listed | {str(path.relative_to(tree)) for path in (tree / "engine").rglob("*")}


def changed_files(tree, base):
    """(state, path) of the Rust that `tree` changed since the base's commit."""
    rows = git(tree, "diff", "--no-renames", "--name-status", base, "--", "src", "engine", "build.rs", "Cargo.toml", "Cargo.lock").splitlines()
    rows += [f"A\t{path}" for path in git(tree, "ls-files", "--others", "--exclude-standard", "--", "src", "engine").splitlines()]
    return [tuple(row.split("\t", 1)) for row in rows]


def changed_modules(tree, base):
    """The modules `tree` changed since the base's commit; ends with a sentence when the change needs a full build."""
    modules, refused, engine = set(), [], engine_files(tree)
    for state, path in changed_files(tree, base):
        name = re.fullmatch(r"src/modules/(\w+)\.rs", path)
        if not name or name[1] in FIXED or state == "D" or path in engine:
            refused.append(path)
        else:
            modules.add(name[1])
    core = set().union(*(uses(p.read_text()) for p in (tree / "src").glob("*.rs")))
    needed = with_users(modules, tree / "src/modules")
    refused += [f"src/modules/{name}.rs (the library's own code uses it)" for name in sorted(modules & core)]
    if refused:
        sys.exit("a quick build can't show what this changes: " + ", ".join(refused) + ". Build it in a slot: warm_repair.sh claim")
    if core & needed:
        say("note: the library's own code keeps the base's copy of", ", ".join(sorted(core & needed)), "- the batch build has the new one")
    if len(needed) > MOST_MODULES:
        sys.exit(f"{len(needed)} modules use what this changes: build it in a slot instead (warm_repair.sh claim)")
    if not modules:
        sys.exit(f"{tree} changes no module since its base")
    return needed


# --- the base ---

HOOK = """
/// Set by a quick build (quick_repair.py): its modules answer instead of the ones compiled in here.
pub struct Quick {
    pub modules: &'static [&'static str],
    pub repairs: &'static [&'static RustRepairMeta],
    pub dispatch: fn(&str, &[&str]) -> Option<String>,
}
pub static QUICK: std::sync::OnceLock<Quick> = std::sync::OnceLock::new();

pub fn rust_only_repairs() -> &'static [&'static RustRepairMeta] {
    static ALL: std::sync::OnceLock<Vec<&'static RustRepairMeta>> = std::sync::OnceLock::new();
    ALL.get_or_init(|| {
        let Some(quick) = QUICK.get() else { return shipped_repairs().to_vec() };
        let mut all: Vec<_> = shipped_repairs().iter().copied().filter(|m| !quick.modules.contains(&m.module)).collect();
        all.extend(quick.repairs);
        all
    })
}

pub fn dispatch(name: &str, args: &[&str]) -> Option<String> {
    match (QUICK.get(), name.split_once('.')) {
        (Some(quick), Some((module, _))) if quick.modules.contains(&module) => (quick.dispatch)(name, args),
        _ => shipped_dispatch(name, args),
    }
}
"""


def swap(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        sys.exit(f"{path.name} no longer has exactly one `{old}`: quick_repair.py's patch of the base needs updating")
    path.write_text(text.replace(old, new))


def patch(tree, rules):
    """Make a checkout of the library one that quick builds can extend. Only the base's own worktree is ever patched."""
    written = 'fs::write(out_dir.join("modules_generated.rs"), out)'
    swap(tree / "build.rs", written, 'let out = out.replace("pub fn rust_only_repairs()", "pub fn shipped_repairs()")'
         '.replace("pub fn dispatch(name", "pub fn shipped_dispatch(name");\n    ' + written)
    swap(tree / "engine/build.rs", 'PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).parent().expect("the library\'s folder").join("rules")',
         f"PathBuf::from({json.dumps(str(rules))})")
    swap(tree / "Cargo.toml", 'crate-type = ["rlib", "cdylib"]', 'crate-type = ["rlib"]')
    table = tree / "src/modules/mod.rs"
    table.write_text(table.read_text() + HOOK)
    for path in (tree / "src").rglob("*.rs"):  # a module compiled outside the crate still reaches what its siblings share
        text = path.read_text()
        opened = re.sub(r"\bpub\((?:crate|super)\)", "pub", text)
        if path == tree / "src/lib.rs":
            opened = re.sub(r"(?m)^mod (\w+);", r"pub mod \1;", opened)
        if opened != text:
            path.write_text(opened)


def rustc():
    return subprocess.run(["rustc", "--version"], capture_output=True, text=True, check=True).stdout.strip()


def current_base():
    """The newest base's facts, or None: its commit, the library, and the rustc that built it."""
    try:
        facts = json.loads((slots() / "base" / "latest.json").read_text())
    except (OSError, ValueError):
        return None
    return facts if Path(facts["library"]).exists() else None


def shared_change(base):
    """Whether main's Rust that other code uses moved since `base`; a new or changed leaf module doesn't make a base old."""
    repo = slots() / "repo.git"
    paths = git(repo, "diff", "--no-renames", "--name-only", "--diff-filter=MD", base, "origin/main", "--", "src", "engine", "build.rs").splitlines()
    if any(not path.startswith("src/modules/") for path in paths):
        return True
    names = "|".join(Path(path).stem for path in paths)
    return bool(names) and bool(git(repo, "grep", "-l", "-E", f"(super|modules)::({names})\\b", "origin/main", "--", "src", check=False))


def build_base():
    home = slots() / "base"
    with locked("base") as lock:
        if lock is None:
            sys.exit("another session is building the base; `new` works again when it is done")
        if warm("setup").returncode:
            sys.exit("warm_repair.sh setup failed")
        repo, tree = slots() / "repo.git", home / "dr"
        git(repo, "fetch", "-q", "origin")
        commit = git(repo, "rev-parse", "origin/main")
        folder = home / commit
        folder.mkdir(parents=True, exist_ok=True)
        if not (tree / ".git").exists():
            git(repo, "worktree", "prune")
            git(repo, "worktree", "add", "-q", "--detach", str(tree), commit)
        git(tree, "reset", "-q", "--hard")
        git(tree, "checkout", "-q", "--detach", commit)
        # the rules as they were beside this engine: the worktree moves on, and an older engine refuses newer rules
        shutil.copytree(tree / "rules", folder / "rules", dirs_exist_ok=True)
        patch(tree, folder / "rules")
        say(f"building the base at {commit[:9]} (a full compile: minutes, and longer while other builds hold the compile tokens)")
        # opt-level 1: the base only has to answer the same, not fast
        done = subprocess.run(["cargo", "build", "--release", "--lib", "--config", "profile.release.opt-level=1",
                               "--message-format=json-render-diagnostics"], cwd=tree, stdout=subprocess.PIPE, text=True)
        built = [name for line in done.stdout.splitlines() if line.startswith("{")
                 for name in json.loads(line).get("filenames") or [] if re.search(r"/libdecomprepair_(core|engine)[^/]*\.rlib$", name)]
        if done.returncode or not any("libdecomprepair_core" in name for name in built):
            sys.exit("the base did not compile")
        for library in built:
            shutil.copyfile(library, folder / Path(library).name)
        facts = {"commit": commit, "library": str(folder / "libdecomprepair_core.rlib"), "rustc": rustc(), "at": time.time()}
        temporary = home / "latest.tmp"
        temporary.write_text(json.dumps(facts))
        used = {read_base(path.parent)["commit"] for path in (slots() / "quick").glob("*/.quick-base")}
        os.replace(temporary, home / "latest.json")
        for old in home.iterdir():  # bases this script made that no worktree was started from
            if re.fullmatch(r"[0-9a-f]{40}", old.name) and old.name != commit and old.name not in used:
                shutil.rmtree(old)
    print(folder / "libdecomprepair_core.rlib")


# --- a quick worktree ---

def read_base(tree):
    try:
        return json.loads((tree / ".quick-base").read_text())
    except OSError:
        sys.exit(f"{tree} is not a quick worktree: `quick_repair.py new BRANCH` makes one")


def new(branch):
    base = current_base()
    if base is None or base["rustc"] != rustc():
        sys.exit("no base built with this rustc yet: run `quick_repair.py base` once (a full compile), then this again")
    tree = slots() / "quick" / re.sub(r"[^\w.-]", "_", branch)
    if tree.exists():
        sys.exit(f"{tree} exists already: go on in it, or pick another branch name")
    tree.parent.mkdir(exist_ok=True)
    repo = slots() / "repo.git"
    git(repo, "worktree", "add", "-q", "-b", branch, str(tree), base["commit"])
    (tree / ".quick-base").write_text(json.dumps(base))
    exclude = repo / "info" / "exclude"
    known = exclude.read_text() if exclude.exists() else ""
    if ".quick-base" not in known.split():
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text(known.rstrip("\n") + "\n.quick-base\n/.quick/\n")
    print(tree)


OVERLAY = """#![allow(warnings)]
pub use decomprepair_core::*;
pub mod modules {
    pub use decomprepair_core::modules::*;
%(modules)s
}
fn answer(name: &str, args: &[&str]) -> Option<String> {
    match name.split_once('.')?.0 {
%(arms)s
        _ => None,
    }
}
extern "C" fn install() {
    let _ = decomprepair_core::modules::QUICK.set(decomprepair_core::modules::Quick {
        modules: &[%(names)s],
        repairs: &[%(repairs)s],
        dispatch: answer,
    });
}
// before main, so that the test harness has it too
#[used]
#[cfg_attr(target_os = "macos", link_section = "__DATA,__mod_init_func")]
#[cfg_attr(not(target_os = "macos"), link_section = ".init_array")]
static INSTALL: extern "C" fn() = install;
#[cfg(not(test))]
#[path = "cli.rs"]
mod cli;
#[cfg(not(test))]
fn main() { cli::main() }
"""


def overlay(tree, names):
    """The source of the small crate: the changed modules over everything else of the base."""
    folder = (tree / "src/modules").resolve()
    text = {name: (folder / f"{name}.rs").read_text() for name in sorted(names)}
    return OVERLAY % {
        "modules": "\n".join(f"    #[path = {json.dumps(str(folder / name) + '.rs')}]\n    pub mod {name};" for name in text),
        "arms": "\n".join(f'        "{name}" => modules::{name}::dispatch(name, args),' for name in text if "pub fn dispatch" in text[name]),
        "names": ", ".join(f'"{name}"' for name in text),
        "repairs": ", ".join(f"&modules::{name}::REPAIR_META" for name in text if "pub const REPAIR_META" in text[name]),
    }


def build_engine(tree, only):
    """Test the rule engine's crate and build its command. Cargo does it, so it waits for a compile token like any other compile."""
    cargo = ["cargo", "--config", "build.jobs=4"]
    for command in ([*cargo, "test", "--release", "-p", ENGINE, "--lib", "--test", "rule_files", *(["--", only] if only else [])],
                    [*cargo, "build", "--release", "-p", ENGINE, "--bin", "decomprepair-rules"]):
        if subprocess.run(command, cwd=tree, stdout=sys.stderr).returncode:
            sys.exit("the rule engine does not compile, or a test fails")
    say("the library's modules were not compiled against it: the batch build does that")
    print(tree / "target/release/decomprepair-rules")


def build(tree, only):
    tree = tree.resolve()
    base = read_base(tree)
    changed = {path for _state, path in changed_files(tree, base["commit"])}
    if changed and changed <= engine_files(tree):
        return build_engine(tree, only)
    if base["rustc"] != rustc():
        sys.exit("rustc changed since this worktree's base was built: commit, run `quick_repair.py base`, and start a new worktree")
    names = changed_modules(tree, base["commit"])
    out = tree / ".quick"
    out.mkdir(exist_ok=True)
    (out / "main.rs").write_text(overlay(tree, names))
    (out / "cli.rs").write_text((tree / "src/bin/decomprepair.rs").read_text().replace("\nfn main()", "\npub fn main()"))
    version = re.search(r'(?m)^version = "(.*)"', (tree / "Cargo.toml").read_text())[1]
    env = {**os.environ, "CARGO_PKG_VERSION": f"{version}+quick"}
    command = ["nice", "-n", "20", "rustc", "--edition=2021", "--crate-name", "decomprepair", "-O", "-C", "codegen-units=4",
               "--extern", f"decomprepair_core={base['library']}", "-L", f"dependency={Path(base['library']).parent}", str(out / "main.rs")]
    say(f"compiling {len(names)} module(s):", " ".join(sorted(names)))
    jobs = [subprocess.Popen([*command, *extra], env=env) for extra in
            (["-o", str(out / "decomprepair")], ["--test", "-o", str(out / "tests")])]
    if any([job.wait() for job in jobs]):
        sys.exit("it does not compile")
    if subprocess.run([str(out / "tests"), "-q", *([only] if only else [])], cwd=tree, stdout=sys.stderr).returncode:
        sys.exit("a unit test fails")
    if git(tree, "diff", "--name-only", base["commit"], "--", "tests"):
        say("note: files under tests/ are not run here; the batch build runs", ", ".join(BATCH_TESTS))
    print(out / "decomprepair")


def drop(tree):
    tree = tree.resolve()
    read_base(tree)
    dirty = git(tree, "status", "--porcelain")
    branch = git(tree, "symbolic-ref", "--short", "HEAD")
    git(tree, "fetch", "-q", "origin")
    head = git(tree, "rev-parse", "HEAD")
    if not dirty and git(tree, "rev-list", "HEAD", "--not", "--remotes=origin") and head not in merged_heads(branch):
        dirty = "commits that are not on origin and not in a merged pull request"
    if dirty:
        sys.exit(f"{tree} still has work in it, not removed:\n{dirty}")
    # --force only for what this script put there (.quick, .quick-base): everything else was just checked
    git(slots() / "repo.git", "worktree", "remove", "--force", str(tree))
    git(slots() / "repo.git", "branch", "-D", branch)
    print(f"removed {tree}")


def merged_heads(branch):
    """The last commits of `branch`'s merged pull requests: a squash merge leaves the branch's own commits on no remote branch."""
    found = gh("pr", "list", "--head", branch, "--state", "merged", "--json", "headRefOid")
    return {pull["headRefOid"] for pull in json.loads(found.stdout or "[]")} if found.returncode == 0 else set()


# --- the batch ---

def gh(*args):
    return subprocess.run(["gh", *args, "--repo", gh_repo()], capture_output=True, text=True)


def waiting_pulls(without):
    found = gh("pr", "list", "--label", LABEL, "--state", "open", "--limit", "100", "--json",
               "number,title,headRefOid,createdAt,isDraft,isCrossRepository")
    if found.returncode:
        sys.exit(f"gh can't list the pull requests: {found.stderr.strip()}")
    return sorted((pull for pull in json.loads(found.stdout)  # a fork's code is a person's to look at first
                   if not pull["isDraft"] and not pull["isCrossRepository"] and pull["number"] not in without),
                  key=lambda pull: pull["number"])


def ready(pulls, now):
    ages = [now - calendar.timegm(time.strptime(pull["createdAt"], "%Y-%m-%dT%H:%M:%SZ")) for pull in pulls]
    return len(pulls) >= BATCH_SIZE or any(age >= BATCH_WAIT for age in ages)


def batch(now, without):
    with locked("batch") as lock:
        if lock is None:
            say("another session is building a batch; what you opened since goes into the next one")
            return NOT_YET
        pulls = waiting_pulls(without)
        if not pulls or not now and not ready(pulls, time.time()):
            say(f"{len(pulls)} pull request(s) labelled {LABEL} wait; a batch starts at {BATCH_SIZE} or after"
                f" {BATCH_WAIT // 3600} hours (--now builds them anyway)")
            return NOT_YET
        name = slots() / "batch-branch"  # kept until the slot is given back: the queue remembers a place by its branch
        if not name.exists():
            name.write_text(time.strftime("batch/%Y%m%d-%H%M%S"))
        branch = name.read_text()
        claimed = warm("claim", branch)
        if claimed.returncode:
            return claimed.returncode
        tree = claimed.stdout.strip().splitlines()[-1]
        try:
            code = build_batch(tree, branch, pulls)
        finally:
            warm("git", tree, branch, "reset", "-q", "--hard", "origin/main")
            warm("release", tree, branch)
            name.unlink()
    base = current_base()
    if code == 0 and base and time.time() - base["at"] > BASE_AGE:
        git(slots() / "repo.git", "fetch", "-q", "origin")
        if shared_change(base["commit"]):
            say("main's shared code moved: building the base again")
            build_base()
    return code


def rule_tests(tree):
    """The targets under tests/ that run the shipped rules and aren't in every batch: registry_rules, converted_rules..."""
    return tuple(path.stem for path in sorted((Path(tree) / "tests").glob("*.rs"))
                 if path.stem not in BATCH_TESTS and RUNS_RULES.search(path.read_text(errors="replace")))


def build_batch(tree, branch, pulls):
    taken = []
    for pull in pulls:
        fetched = warm("git", tree, branch, "fetch", "-q", "origin", f"pull/{pull['number']}/head").returncode == 0
        if fetched and warm("git", tree, branch, "merge", "-q", "--no-edit", pull["headRefOid"]).returncode == 0:
            taken.append(pull)
            continue
        if fetched:
            warm("git", tree, branch, "merge", "--abort")
        say(f"left out #{pull['number']} ({pull['title']}): it conflicts with main or an earlier one; rebase it")
    if not taken:
        say("nothing to build")
        return 1
    numbers = " ".join(f"#{pull['number']}" for pull in taken)
    tests = BATCH_TESTS
    changed = warm("git", tree, branch, "diff", "--name-only", "origin/main...HEAD")
    if changed.returncode or any(path.startswith(RULE_PATHS) for path in changed.stdout.splitlines()):
        tests += rule_tests(tree)
    log = slots() / "batch.log"
    say(f"building {numbers} together in {tree} (log: {log})")
    with open(log, "w") as out:
        for command in (["build", "--release"], ["test", "--release", *(word for test in tests for word in ("--test", test))],
                        ["test", "--release", "-p", ENGINE, "--lib"]):
            if subprocess.run(["cargo", *command], cwd=tree, stdout=out, stderr=subprocess.STDOUT).returncode:
                out.flush()
                say("\n".join(log.read_text(errors="replace").splitlines()[-60:]))
                say(f"cargo {command[0]} failed, so nothing was merged. The lines above name the module: fix its pull request,"
                    f" or leave it out with --without N. In this batch: {numbers}")
                return 1
    failed = 0
    for pull in taken:
        # the commit that was built, or nothing: a push made meanwhile waits for the next batch
        merged = gh("pr", "merge", str(pull["number"]), "--squash", "--delete-branch", "--match-head-commit", pull["headRefOid"])
        failed += merged.returncode != 0
        print(f"#{pull['number']} " + ("merged" if merged.returncode == 0 else f"not merged: {merged.stderr.strip()}"), flush=True)
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("new").add_argument("branch")
    one = commands.add_parser("build")
    one.add_argument("dir", type=Path)
    one.add_argument("test", nargs="?", default="")
    commands.add_parser("drop").add_argument("dir", type=Path)
    commands.add_parser("base")
    many = commands.add_parser("batch")
    many.add_argument("--now", action="store_true")
    many.add_argument("--without", type=int, action="append", default=[])
    args = parser.parse_args(argv)
    if args.command == "batch":
        return batch(args.now, args.without)
    {"new": lambda: new(args.branch), "build": lambda: build(args.dir, args.test), "drop": lambda: drop(args.dir),
     "base": build_base}[args.command]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
