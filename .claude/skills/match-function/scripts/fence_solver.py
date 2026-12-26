#!/usr/bin/env python3
"""Solve the `do { } while (0)` depths of all statements together, from the compiler's own allocation table (GBA: agbcc,
old_agbcc).

For a near-match whose rows are register rows. GCC hands out registers in the order of `floor_log2(refs) * refs /
live_length`; a reference inside a one-shot loop counts once more and the loop emits no code, so fences move values up
that order. The fence families try one statement at a time, and often no single step improves the score although five
fences together are exact. This compiles the candidate once, then once per place a fence can stand, reads what each adds
to each value, replays `global.c` with every combination a beam search reaches (decomp-repair's `fence_depths`, which has
the arithmetic), and judges only the few whose replay gives every value the target's register.

    fence_solver.py CAND.c --slug SLUG --function FUNC [-o BEST.c] [--limit 24] [--rounds 2] [--seconds 120]
                    [--repairs MODULE,rule:ID,... [--starts 6] [--levels 1]] [--search SECONDS [--moves MODULE,...]]

It prints the values in the wrong register (pseudo number, its register, the target's), each plan it judged with its
score, and the best C goes to `-o` (default: CAND.fenced.c beside the candidate). About 0.1 s a compile: 60 places take
some 10 s. Exit 0 when the best is an exact match, 1 when not.

What it can't do: a register that a block-local value has wrong ("local"), an instruction that differs, or an order no
weight gives. Then the C still lacks a value or has one too many (a slot pointer in a local, a dead test that keeps a load
in place): fix that first, even when the score gets worse, and run this again on the result. A candidate that already
has fences is solved from where they are, then, when that is no match, again with all of them opened (a fence around a
whole `if (a && b)` weights `a` too, which no deeper fence takes back).

`--repairs` gives it other starts: the children the named repairs make of the candidate, those with the fewest rows that
are not register rows first, whatever they score. The right instructions with every register wrong often score worse than
the draft (a handle resolve in the game's spelling: 230 -> 1400, then solved to 0), so a ranking by score never reaches
them. `--levels 2` makes children of the best children too, for a function with several places to change.

A row can also hang on a value the replay does not see (a block-local one, a reload). So when no plan is left, `climb`
fences one statement at a time and keeps the best by the judge, and the solver runs again on that, for `--seconds` a start.

`--search SECONDS` is for what no plan and no single fence reaches: an annealing search over fence depths and the children
of `--moves` together (default: `never_true_arm`, tests that are never true, which give a value references and a longer
life), worse steps taken on the way. Several fences and tests that each score worse alone were exact together (475 -> 0 in
130 compiles). With `--moves thumb_handle_resolve_forms` it picks a spelling per place. It runs on every start's result.

Nothing is recorded or claimed. Needs a `decomprepair` with `fence_depths` (`warm_repair.sh tool`, or `--tool PATH`), and
the same `decomp` and DECOMP_HOME as fast_judge.py.
"""
import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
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

    def children(self, repair, judge, source):
        """The sources a repair module (or `rule:ID`) makes of `source`, with the function's assembly, header and flags."""
        with tempfile.TemporaryDirectory(prefix="fences-") as folder:
            files = {"c": source, "h": judge.header, "s": judge.asm}
            for kind, text in files.items():
                (Path(folder) / f"f.{kind}").write_text(text or "")
            done = subprocess.run(
                [self.tool, "run", repair, f"{folder}/f.c", "--function", judge.name, "--header", f"{folder}/f.h", "--asm",
                 f"{folder}/f.s", "--arch", "arm", "--flags", " ".join(judge.compiler["flags"])],
                capture_output=True, text=True, timeout=300)
        if done.returncode:
            raise SystemExit(f"{repair}: {done.stderr.strip() or 'the library refused it'}")
        return [child["source"] for child in json.loads(done.stdout)]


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


def climb(library, judge, source, until, say=print):
    """(score, C) after fencing the one statement the judge likes best, again and again while that improves."""
    best = judge.score(source)
    while best and time.monotonic() < until:
        found = []
        for site in range(len(library.call("fence_depths.sites", source, judge.name) or [])):
            for depth in (1, 3):
                fenced = library.call("fence_depths.apply", source, judge.name, [[site, depth]])
                got = judge.score(fenced) if fenced else None
                if got is not None:
                    found.append((got, depth, site, fenced))
        if not found or min(found)[0] >= best:
            break
        best, _, _, source = min(found)
        say(f"  {best}: one more fence")
    return best, source


def settle(library, dumps, judge, source, limit, rounds, seconds):
    """(score, C) of the solver and `climb` in turn, while either improves and at most about `seconds`."""
    best, until = judge.score(source), time.monotonic() + seconds
    while best:
        before = best
        for start in starts(library, source, judge.name):
            if start != source:
                print("with every fence opened:")
            got, better = descend(library, dumps, judge, start, limit, rounds)
            if better is not None and got < best:
                best, source = got, better
                break
        if best:
            got, better = climb(library, judge, source, until)
            if got < best:
                best, source = got, better
        if best >= before or time.monotonic() >= until:
            break
    return best, source


# what a search added and may take away again: a fence around one statement, a test that is never true
ADDED = re.compile(r"do \{ ?(?P<kept>[^{}]*;) ?\} while \(0\);|if \(\(u(?:8|16)\) ?\([^;{}]*& 0x[0-9A-Fa-f]*00\) [^;{}]*;")


class Moves:
    """The single edits a search may make to a source: a fence around one statement, one of those (or of the tests that are
    never true) taken away, or a child of one of `repairs`. A
    module with `moves` gives all of them, the others their usual, capped children. Those of a source are kept while it is
    the current one."""

    def __init__(self, library, judge, repairs):
        self.library, self.judge, self.repairs, self.kept = library, judge, repairs, {}
        self.given = set()  # what the start came with is not taken away: without its dead test a resolve is the draft again

    def of(self, repair, source):
        if self.kept.get(repair, ("",))[0] != source:
            found = self.library.call(f"{repair}.moves", source, self.judge.name, self.judge.header or "")
            self.kept[repair] = source, found if found is not None else self.library.children(repair, self.judge, source)
        return self.kept[repair][1]

    def places(self, source):
        if self.kept.get("", ("",))[0] != source:
            self.kept[""] = source, len(self.library.call("fence_depths.sites", source, self.judge.name) or [])
        return self.kept[""][1]

    def draw(self, source, chance):
        """`source` with one random edit, or None when the drawn kind has none here."""
        repair = chance.choice(["", *self.repairs]) if chance.random() < 0.6 else ""
        if repair:
            found = self.of(repair, source)
            # the likely ones stand first in a module's list
            return found[min(chance.randrange(len(found)), chance.randrange(len(found)))] if found else None
        if chance.random() < 0.3:
            there = [hit for hit in ADDED.finditer(source) if hit[0] not in self.given]
            hit = chance.choice(there) if there else None
            # a test may be an `else` arm or a whole body: an empty statement keeps that C valid
            return hit and source[:hit.start()] + (hit["kept"] or ";") + source[hit.end():]
        places = self.places(source)
        return self.library.call("fence_depths.apply", source, self.judge.name,
                                 [[chance.randrange(places), chance.choice((1, 1, 1, 2, 3))]]) if places else None


def search(moves, judge, source, seconds, seed=0, say=print):
    """(score, C): annealing from `source` over `moves` for `seconds`; the same seed and speed give the same walk."""
    chance, began = random.Random(seed), time.monotonic()
    best = current = judge.score(source)
    moves.given = {hit[0] for hit in ADDED.finditer(source)}
    kept, scores = source, {source: current}
    warm = max(30, current / 20)
    while best and time.monotonic() - began < seconds:
        tried = source
        for _ in range(chance.choice((1, 1, 1, 2, 2, 3))):
            tried = tried and moves.draw(tried, chance)
        if not tried or tried == source:
            continue
        if tried not in scores:
            scores[tried] = judge.score(tried)
        got = scores[tried]
        heat = 1 + warm * (1 - (time.monotonic() - began) / seconds)
        if got is None or got > current and chance.random() >= math.exp((current - got) / heat):
            if chance.random() < 0.004:
                source, current = kept, best  # lost: back to the best
            continue
        source, current = tried, got
        if got < best:
            best, kept = got, tried
            say(f"  {best}: {round(time.monotonic() - began)} s, {len(scores)} judged")
    return best, kept


def structure_first(judge, sources):
    """[(rows that are not register rows, score, C)] best first, one C for each distinct set of rows."""
    seen = {}
    for source in sources:
        score, rows = judge.rows(source)
        if score is not None:
            other = sum(row[0].strip() not in ("", "r") for row in rows)
            seen.setdefault(tuple(rows), (other, score, source))
    return sorted(seen.values(), key=lambda row: row[:2])


def repaired(library, judge, source, repairs, wide, levels):
    """The candidate and the children of the named repairs, `structure_first`; each level repairs the `wide` best again."""
    kept, done = structure_first(judge, [source]), set()
    for _ in range(levels):
        parents = [row[2] for row in kept[:wide] if row[2] not in done]
        done.update(parents)
        born = [child for parent in parents for repair in repairs for child in library.children(repair, judge, parent)]
        kept = structure_first(judge, dict.fromkeys([row[2] for row in kept] + born))
        if kept[0][:2] == (0, 0):
            break
    return kept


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
    ap.add_argument("--seconds", type=int, default=120, help="time for the solver and the climb on one start (default 120)")
    ap.add_argument("--repairs", default="", help="repair modules (or rule:ID) whose children are solved too, comma-separated")
    ap.add_argument("--starts", type=int, default=6, help="with --repairs: how many of the children to solve (default 6)")
    ap.add_argument("--search", type=int, default=0, metavar="SECONDS", help="then anneal fences and --moves together this long, a start")
    ap.add_argument("--moves", default="never_true_arm", help="the repair modules --search takes edits from, comma-separated")
    ap.add_argument("--seed", type=int, default=0, help="for --search: another walk")
    ap.add_argument("--levels", type=int, default=1, help="with --repairs: repair the best children again, this deep")
    ap.add_argument("--tool", help="a built decomprepair")
    ap.add_argument("--home")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)  # a run of minutes, often read from a file while it goes
    fast_judge.claimlost.warn()
    library = find_tool(a.tool)
    given, best, source = Path(a.source).read_text(), None, None
    repairs = [name for name in a.repairs.split(",") if name]
    with fast_judge.Judge(a.slug, a.function, home=a.home) as judge:
        dumps, before = Dumps(judge), judge.score(given)
        if before is None:
            raise SystemExit("the candidate does not compile")
        moves = Moves(library, judge, [name for name in a.moves.split(",") if name])
        tried = repaired(library, judge, given, repairs, a.starts, a.levels)[:a.starts] if repairs else [(0, before, given)]
        for other, score, start in tried:
            if repairs:
                print(f"start {score}, {other} rows that are not registers:")
            got, better = settle(library, dumps, judge, start, a.limit, a.rounds, a.seconds)
            if a.search and got:
                got, better = search(moves, judge, better, a.search, a.seed)
            if got < (before if best is None else best):
                best, source = got, better
            if got == 0:
                break
    if best is None:
        print("no plan is better than the candidate")
        return 1 if before else 0
    out = Path(a.out) if a.out else Path(a.source).with_suffix(".fenced.c")
    out.write_text(source)
    print(f"best {best}: {out}")
    return 1 if best else 0


if __name__ == "__main__":
    sys.exit(main())
