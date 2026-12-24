#!/usr/bin/env python3
"""Solve the `do { } while (0)` depths of all statements together, from the compiler's own allocation table (GBA: agbcc,
old_agbcc).

For a near-match whose rows are register rows. GCC hands out registers in the order of `floor_log2(refs) * refs /
live_length`; a reference inside a one-shot loop counts once more and the loop emits no code, so fences move values up
that order. The fence families try one statement at a time, and often no single step improves the score although five
fences together are exact. This compiles the candidate once, then once per place a fence can stand, reads what each adds
to each value, replays `global.c` with every combination a beam search reaches (decomp-repair's `fence_depths`, which has
the arithmetic), and judges only the few whose replay gives every value the target's register.

    fence_solver.py CAND.c --slug SLUG --function FUNC [-o BEST.c] [--limit 24] [--rounds 2]

It prints the values in the wrong register (pseudo number, its register, the target's), each plan it judged with its
score, and the best C goes to `-o` (default: CAND.fenced.c beside the candidate). About 0.1 s a compile: 60 places take
some 10 s. Exit 0 when the best is an exact match, 1 when not.

What it can't do: a register that a block-local value has wrong ("local"), an instruction that differs, or an order no
weight gives. Then the C still lacks a value or has one too many (a slot pointer in a local, a dead test that keeps a load
in place): fix that first, even when the score gets worse, and run this again on the result. A candidate that already
has fences is solved from where they are, then, when that is no match, again with all of them opened (a fence around a
whole `if (a && b)` weights `a` too, which no deeper fence takes back).

Nothing is recorded or claimed. Needs a `decomprepair` with `fence_depths` (`warm_repair.sh tool`, or `--tool PATH`), and
the same `decomp` and DECOMP_HOME as fast_judge.py.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fast_judge  # noqa: E402

COMPILERS = {"agbcc": "agbcc", "old_agbcc": "old_agbcc"}  # toolchain id -> the program in the agbcc folder
JOBS = 2  # the skill's limit on parallel compiles
ESCAPES = str.maketrans({"\\": "\\\\", "\t": "\\T", "\n": "\\N", ",": "\\C", "[": "\\L", "]": "\\R", "(": "\\P",
                         ")": "\\Q", "=": "\\E", "{": "\\B", "}": "\\D"})


def encode(value):
    """A value in the library's argument form (decomp-repair docs/INTERFACE.md)."""
    if isinstance(value, str):
        return "u:" + value.translate(ESCAPES)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(encode(v) for v in value) + "]"
    return str(int(value))


def plain(value):
    """The CLI's JSON with its `{"t": [...]}` tuples as lists."""
    if isinstance(value, dict):
        return [plain(v) for v in value["t"]]
    return [plain(v) for v in value] if isinstance(value, list) else value


class Library:
    def __init__(self, tool):
        self.tool = tool

    def call(self, name, *args):
        line = "\t".join([name, *map(encode, args)]) + "\n"
        done = subprocess.run([self.tool], input=line, capture_output=True, text=True, timeout=300)
        return plain(json.loads(done.stdout)) if done.returncode == 0 and done.stdout.strip() else None


def find_tool(explicit=None):
    """A built `decomprepair` that has `fence_depths`: the one named, else any warm slot's, newest first."""
    slots = Path(os.environ.get("DECOMP_REPAIR_SLOTS") or Path.home() / ".cache" / "decomp-repair-slots")
    built = sorted(slots.glob("[0-9]*/dr/target/release/decomprepair"), key=lambda p: -p.stat().st_mtime)
    for tool in [explicit] if explicit else built:
        if Library(str(tool)).call("fence_depths.sites", "void f(void) { g(); }", "f"):
            return Library(str(tool))
    raise SystemExit("no built decomprepair here has fence_depths: a builder makes one in a slot "
                     "(cargo build --release --bin decomprepair), or name one with --tool")


class Dumps:
    """The allocator's dumps for a candidate, from the compiler run by hand with the function's own flags."""

    def __init__(self, judge):
        from decompnet import toolchains
        program = COMPILERS.get(judge.compiler["toolchain"])
        if not program:
            raise SystemExit(f"fence_solver.py reads the tables of {' and '.join(COMPILERS)}; this function's compiler is "
                             f"{judge.compiler['toolchain']} (alloc_roles.py replays the MIPS ones)")
        folder = toolchains.path("agbcc")
        self.program, self.include = folder / "bin" / program, folder / "include"
        self.cpp = toolchains.path("arm-gnu") / "bin" / "arm-none-eabi-cpp"
        self.flags, self.header, self.name = judge.compiler["flags"], judge.header, judge.name

    def of(self, source):
        """[lreg, greg, assembly], each cut to the function; None when it does not compile."""
        with tempfile.TemporaryDirectory(prefix="fences-") as folder:
            work = Path(folder)
            (work / "c.c").write_text(self.header + "\n" + source)
            for command in ([self.cpp, "-P", "-nostdinc", "-undef", "-I", self.include, "c.c", "-o", "c.i"],
                            [self.program, *self.flags, "-dl", "-dg", "-dp", "c.i", "-o", "c.s"]):
                if subprocess.run([str(c) for c in command], cwd=work, capture_output=True, timeout=60).returncode:
                    return None
            if not (work / "c.i.greg").exists():
                return None
            return [self.section((work / "c.i.lreg").read_text()), self.section((work / "c.i.greg").read_text()),
                    self.code((work / "c.s").read_text())]

    def section(self, dump):
        return next((";; Function " + part for part in dump.split(";; Function ") if part.split(maxsplit=1)[:1] == [self.name]), "")

    def code(self, text):
        at = text.find(f"\n{self.name}:\n")
        return text[at + 1:text.find("\n.Lfe", at)] if at >= 0 else ""


def solve(library, dumps, judge, source, limit, say=print):
    """(score, C) of the best plan for `source`, or (None, None) when none beats it."""
    name = judge.name
    score, rows = judge.rows(source)
    base = dumps.of(source)
    if score is None or base is None:
        raise SystemExit("the candidate does not compile")
    if not score:
        return 0, source
    places = library.call("fence_depths.sites", source, name) or []

    def probe(site):
        fenced = library.call("fence_depths.apply", source, name, [[site, 1]])
        return fenced and dumps.of(fenced)
    with ThreadPoolExecutor(JOBS) as pool:
        probes = [[site, *compiled] for site, compiled in enumerate(pool.map(probe, range(len(places)))) if compiled]
    answer = library.call("fence_depths.solve", name, base, [list(r) for r in rows], probes, limit)
    if answer is None:
        raise SystemExit(f"no allocation table: is the function in the file under the name {name}?")
    values, reproduced, wrong, local, plans = answer
    say(f"{score}: {len(wrong)} values in the wrong register, {local} of them local; {len(probes)} places; "
        f"the replay gives {reproduced} of {values} global values the compiler's own register")
    for pseudo, got, want, votes in wrong:
        say(f"  pseudo {pseudo}: r{got}, the target has r{want} ({votes} operands)")
    if not wrong:
        say("  every value is in the target's register: the rows are not the allocator's, no fence can help")
    best, chosen = score, None
    for left, depths in plans:
        fenced = library.call("fence_depths.apply", source, name, depths)
        got = fenced and judge.score(fenced)
        if got is None or got is False:
            continue
        where = ", ".join(f"{' '.join(source[places[s][1]:places[s][2]].split())[:32]!r} ({places[s][0]}) x{d}" for s, d in depths)
        say(f"  {got}{'' if not left else f' (replay leaves {left} operands)'}: {where}")
        if got < best:
            best, chosen = got, fenced
        if best == 0:
            break
    return (best, chosen) if chosen else (None, None)


def descend(library, dumps, judge, source, limit, rounds):
    """`solve`, again from its answer while that improves, `rounds` times at most: the best (score, C), or (None, None)."""
    best = (None, None)
    for _ in range(max(1, rounds)):
        got, better = solve(library, dumps, judge, source, limit)
        if better is None:
            break
        best, source = (got, better), better
        if not got:
            break
    return best


def starts(library, source, name):
    """The candidate, and the candidate with its fences opened when it has any."""
    opened = library.call("scaffold_strip.unfence", source, name)
    return [source, opened] if opened and opened != source else [source]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--function", required=True)
    ap.add_argument("-o", "--out", help="where the best C goes (default: CAND.fenced.c)")
    ap.add_argument("--limit", type=int, default=24, help="plans to judge in a round (default 24)")
    ap.add_argument("--rounds", type=int, default=2, help="solve again from a better candidate, at most this often")
    ap.add_argument("--tool", help="a built decomprepair")
    ap.add_argument("--home")
    a = ap.parse_args(argv)
    fast_judge.claimlost.warn()
    library = find_tool(a.tool)
    given, best, source = Path(a.source).read_text(), None, None
    with fast_judge.Judge(a.slug, a.function, home=a.home) as judge:
        dumps = Dumps(judge)
        for start in starts(library, given, a.function):
            if start != given:
                print("with every fence opened:")
            got, better = descend(library, dumps, judge, start, a.limit, a.rounds)
            if better is not None and got < (judge.score(given) if best is None else best):
                best, source = got, better
            if best == 0:
                break
    if best is None:
        print("no plan is better than the candidate")
        return 1
    out = Path(a.out) if a.out else Path(a.source).with_suffix(".fenced.c")
    out.write_text(source)
    print(f"best {best}: {out}")
    return 1 if best else 0


if __name__ == "__main__":
    sys.exit(main())
