#!/usr/bin/env python3
"""Do today's repairs already reach what a repair request asks for? `repair_queue.py add` runs this before it files.

Of seven requests a builder settled on 2026-12-30, six needed no new repair: today's families reached the match from
the matcher's starting C or from a fresh draft (three by one call_argument_temp_inline on the fresh draft, two by one
step from before.c, one by typed_draft and target_call_arity). The matchers had searched the families by name and tested
their own edited C; nobody had run the families from either start.

    answered.py --slug SLUG --function FUNC [--before A.c] [--after B.c] [--seconds 150] [--out ANSWER.c]

First it compiles `after.c` (without one, `before.c`), when it isn't exact under the function's settings, under the
few other profiles of app/opt_levels.twin_profiles (the other IDO version, the other instruction set where the target
doesn't settle it, -Os for -O2 where games mix them): one compile each. Exact there is an answer, saved as that
function's own profile; only closer is said and the request is filed.

Then it judges a fresh draft and `before.c` and runs prove_chain's greedy chain (every family, up to STEPS steps) from each,
sharing --seconds between them, and stops at the first source that scores 0, or no worse than `after.c` when that is
not exact. An IDO function is judged under the instruction set its target shows. One judge worker, one compile at a time, at most --seconds of wall time (less than a compile more on a busy
machine). Exit 3: answered (the families are named and the C written to --out); 0: not answered within the bound; any
other: it could not check. It reads the project only and submits nothing. Run with a setup.py session's python.
"""
import argparse
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ANSWERED = 3
SECONDS = 150
STEPS = 4


class _Found(BaseException):
    """A source reached the goal. (BaseException: the families' own `except Exception` must not swallow it.)"""


class _Out(BaseException):
    """This start's share of the time is spent."""


def save_as(name, toolchain, flags):
    """How a matcher keeps a match that needs another profile than the function's: that function's own, never a range."""
    return (f"save it as that function's own profile, never a range: suggest(function={name!r}, compiler={toolchain!r}, "
            f"flags={' '.join(flags)!r}, source=<that C>, text=...)")


def check(judge, name, before=None, after=None, seconds=SECONDS, clock=time.monotonic, prover=None, twins=()):
    """(answer, notes): answer is None or (how, score, source); notes say what was tried. `judge` is fast_judge.Judge's
    surface (score, rows, ask, score_under); `prover` is the prove_chain module (a test gives its own); `twins` the
    other (toolchain, flags) the given C is compiled under."""
    if prover is None:
        import prove_chain as prover
    end = clock() + seconds
    score = prover.tolerant(judge.score, None, log=lambda *a: None)
    notes, goal = [], 0
    after_score = score(after) if after else None
    before_score = score(before) if before else None
    # a request whose after.c is a near-miss is answered by getting as close; one that already starts there asks for 0
    if after_score and before_score is not None and after_score < before_score:
        goal = after_score
    starts = []
    try:
        fresh = judge.ask({"op": "brief", "slug": judge.slug, "name": name}).get("draft") or ""
    except (Exception, SystemExit) as error:  # noqa: BLE001 - no draft for this function: before.c is still checked
        fresh = ""
        notes.append(f"no fresh draft ({str(error)[:120]})")
    fresh_score = score(fresh) if fresh else None
    if fresh_score is not None:
        if fresh_score <= goal:
            return ("a fresh draft as it is", fresh_score, fresh), notes
        starts.append(("a fresh draft", fresh, fresh_score))  # first: four of those six were answered from it
    elif fresh:
        notes.append("the fresh draft does not compile")
    label, given, own = ("after.c", after, after_score) if after else ("before.c", before, before_score)
    if given and own != 0:
        answer = _other_profiles(judge, name, label, given, own, twins, end, clock, notes)
        if answer:
            return answer, notes
    if before_score is not None and before_score > goal:
        starts.append(("before.c", before, before_score))
    elif before:
        notes.append("before.c " + ("does not compile" if before_score is None else f"already scores {before_score}"))
    for index, (label, source, first) in enumerate(starts):
        share = (end - clock()) / (len(starts) - index)
        if share <= 0:
            notes.append(f"no time left for {label}")
            continue
        answer = _chain(judge, name, label, source, first, goal, clock() + share, score, clock, prover, notes)
        if answer:
            return answer, notes
    return None, notes


def _other_profiles(judge, name, label, source, own, twins, end, clock, notes):
    """(how, 0, source) when `source` is exact under one of `twins`, else None, noting the lowest one that is closer."""
    if not twins:
        return None
    best = None
    for toolchain, flags in twins:
        if clock() >= end:
            break
        try:
            result = judge.score_under(source, toolchain, flags)
        except (Exception, SystemExit) as error:  # noqa: BLE001 - a profile the judge refuses must not end the check
            notes.append(f"{label} under {toolchain}: not judged ({str(error)[:120]})")
            continue
        profile = f"{toolchain} {' '.join(flags)}"
        was = "does not compile" if own is None else f"scores {own}"
        if result == 0:
            notes.append(save_as(name, toolchain, flags))
            return f"{label} built with {profile} (under its own settings it {was})", 0, source
        if result is not None and (own is None or result < own) and (best is None or result < best[0]):
            best = result, profile, was
    if best:
        notes.append(f"closer under another profile, not exact: {label} scores {best[0]} with {best[1]} "
                     f"(under its own settings it {best[2]})")
    return None


def other_profiles(judge):
    """(the installed twin profiles of the function, the ids of those that aren't installed)."""
    from decompnet import toolchains
    from decompnet.app import opt_levels
    from decompnet.arch.mips_profile_evidence import words_of
    words = (words_of(bytes.fromhex(judge.request["function"]["target"]), judge.big_endian)
             if judge.arch == "mips" else [])
    twins = opt_levels.twin_profiles(judge.compiler["toolchain"], judge.compiler["flags"], words)
    here = [(tc, flags) for tc, flags in twins if toolchains.installed(tc) is not None]
    return here, sorted({tc for tc, _ in twins} - {tc for tc, _ in here})


def _chain(judge, name, label, start, first, goal, deadline, score, clock, prover, notes):
    """prove_chain from one start until a source scores `goal` or `deadline`: (how, score, source) or None."""
    came, judged, lowest = {}, [0], [first]
    generator = prover.generator(judge, name)

    def generate(source):
        if clock() >= deadline:
            raise _Out
        children = generator(source)
        for family, child in children:
            if child != start:
                came.setdefault(child, (source, family))
        return children

    def judged_score(source):
        if clock() >= deadline:
            raise _Out
        result = score(source)
        judged[0] += 1
        if result is not None:
            lowest[0] = min(lowest[0], result)
            if result <= goal:
                raise _Found(result, source)
        return result

    try:
        prover.prove(start, generate, judged_score, None, steps=STEPS, rows=None, log=lambda *a: None, max_judged=0)
    except _Found as found:
        result, source = found.args
        families, node = [], source
        while node in came and len(families) < 50:
            node, family = came[node]
            families.append(family)
        how = " then ".join(reversed(families)) or "a chain of families"
        return f"{how} from {label}", result, source
    except _Out:
        notes.append(f"{label} ({first}): {judged[0]} variants judged, lowest {lowest[0]}, time spent")
        return None
    except (Exception, SystemExit) as error:  # noqa: BLE001 - one start that breaks the search must not end the other
        notes.append(f"{label} ({first}): the search failed ({type(error).__name__}: {str(error)[:120]})")
        return None
    notes.append(f"{label} ({first}): {judged[0]} variants judged, lowest {lowest[0]}")
    return None


def shown_isa(judge):
    """Judge an IDO function under the instruction set its target shows (app/opt_levels.ido_isa). An open function is
    often still on a `-mips2` default over `-mips1` code, where no C is exact: 268 of one game's 343 open ones."""
    from decompnet.app import opt_levels
    from decompnet.arch.mips_profile_evidence import words_of
    if judge.arch != "mips":
        return
    words = words_of(bytes.fromhex(judge.request["function"]["target"]), judge.big_endian)
    flags = opt_levels.ido_isa(judge.compiler["toolchain"], judge.compiler["flags"], words)
    if flags:
        judge.compiler["flags"] = flags  # (the judge's requests and the families both read this)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--function", required=True)
    parser.add_argument("--before")
    parser.add_argument("--after")
    parser.add_argument("--seconds", type=int, default=SECONDS)
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    started = time.monotonic()

    def too_long(*_):
        raise TimeoutError(f"no answer within {args.seconds} s")

    if hasattr(signal, "SIGALRM"):  # a proposal call or a compile that outlasts the bound
        signal.signal(signal.SIGALRM, too_long)
        signal.alarm(args.seconds + 30)
    import fast_judge
    before, after = (Path(path).read_text() if path else None for path in (args.before, args.after))
    with fast_judge.Judge(args.slug, args.function) as judge:
        own = list(judge.compiler["flags"])
        shown_isa(judge)
        twins, absent = other_profiles(judge)
        answer, notes = check(judge, args.function, before, after, args.seconds, twins=twins)
        compiler = dict(judge.compiler)
    if absent:
        notes.append(f"not tried, not installed: {', '.join(absent)}")
    if answer and compiler["flags"] != own and "built with" not in answer[0]:
        # exact only in the instruction set the target shows: the function's settings name the other
        answer = (f"{answer[0]}, judged under {compiler['toolchain']} {' '.join(compiler['flags'])}", *answer[1:])
        notes.append(save_as(args.function, compiler["toolchain"], compiler["flags"]))
    took = f"{time.monotonic() - started:.0f} s"
    for note in notes:
        print(note)
    if not answer:
        if not any("variants judged" in note for note in notes):  # no start compiled: saying "not answered" would claim a search
            print(f"nothing to search from ({took})")
            return 1
        print(f"not answered by today's families ({took})")
        return 0
    how, result, source = answer
    if args.out:
        Path(args.out).write_text(source)
    print(f"already answered: {how} scores {result} ({took})" + (f"; the C is in {args.out}" if args.out else ""))
    return ANSWERED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
