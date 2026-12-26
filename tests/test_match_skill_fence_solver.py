"""fence_solver.py (the match-function skill): the values the library takes and answers with, the dump's function, and
which plan it keeps, with the compiler, the judge and the library stood in for."""
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts"


@pytest.fixture
def solver(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("fence_solver", SCRIPTS / "fence_solver.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    for name in ("fast_judge",):
        sys.modules.pop(name, None)


def test_values_go_out_in_the_librarys_form_and_tuples_come_back_as_lists(solver):
    assert solver.encode("a[1],\n\t\\") == "u:a\\L1\\R\\C\\N\\T\\\\"
    assert solver.encode([[3, "x"], []]) == "[[3,u:x],[]]"
    assert solver.plain({"t": [1, [{"t": ["a", 2]}], None]}) == [1, [["a", 2]], None]


def test_a_dump_is_cut_to_the_function(solver):
    dumps = object.__new__(solver.Dumps)
    dumps.name = "f"
    assert dumps.section(";; Function ff\nno\n;; Function f\nyes\n") == ";; Function f\nyes\n"
    assert dumps.section(";; Function g\n") == ""
    assert dumps.code("\nff:\n\tnop\n.Lfe1:\n\nf:\n\tbx\tlr\n.Lfe2:\n") == "f:\n\tbx\tlr"


class Judge:
    name = "f"
    scores = {"base": 40, "base+0x1": 60, "base+0x2": 10}

    def rows(self, source):
        return self.scores[source], [("r", "a", "b")]

    def score(self, source):
        return self.scores.get(source)


class Dumps:
    def of(self, source):
        return ["l", "g", "s"]


class Library:
    def __init__(self, wrong, plans):
        self.wrong, self.plans, self.probed = wrong, plans, None

    def call(self, name, *args):
        if name == "fence_depths.sites":
            return [["statement", 0, 4]]
        if name == "fence_depths.apply":
            return args[0] + "".join(f"+{s}x{d}" for s, d in args[2])
        self.probed = args[3]
        return [2, 2, self.wrong, 0, self.plans]


def test_the_judge_and_not_the_prediction_picks_the_plan(solver):
    said = []
    library = Library([[20, 0, 1, 3]], [[0, [[0, 1]]], [1, [[0, 2]]], [2, [[0, 3]]]])
    # the plan predicted best scores worse, the last does not compile
    assert solver.solve(library, Dumps(), Judge(), "base", 24, said.append) == (10, "base+0x2")
    assert library.probed == [[0, "l", "g", "s"]]
    assert any("pseudo 20: r0, the target has r1" in line for line in said)


def test_no_plan_is_better(solver):
    said = []
    assert solver.solve(Library([], []), Dumps(), Judge(), "base", 24, said.append) == (None, None)
    assert "no fence can help" in said[-1]


def test_a_fenced_candidate_is_also_solved_with_its_fences_opened(solver):
    class Opens:
        def __init__(self, answer):
            self.answer = answer

        def call(self, name, *args):
            assert name == "scaffold_strip.unfence"
            return self.answer
    assert solver.starts(Opens("bare"), "fenced", "f") == ["fenced", "bare"]
    assert solver.starts(Opens(None), "bare", "f") == ["bare"]


def test_a_better_candidate_is_solved_again(solver, monkeypatch):
    answers = {"base": (60, "a"), "a": (30, "b"), "b": (None, None)}
    monkeypatch.setattr(solver, "solve", lambda library, dumps, judge, source, limit: answers[source])
    assert solver.descend(None, None, None, "base", 24, 5) == (30, "b")
    assert solver.descend(None, None, None, "base", 24, 1) == (60, "a")
    assert solver.descend(None, None, None, "b", 24, 5) == (None, None)


def test_repaired_starts_are_ranked_by_structure_and_not_by_score(solver, capsys):
    class Ranked(Judge):
        def rows(self, source):
            # every register wrong scores worse than one wrong instruction, and is the better start
            return {"draft": (30, [("i", "a", "b")]), "right": (90, [("r", "a", "b")] * 9), "same": (90, [("r", "a", "b")] * 9),
                    "broken": (None, []), "righter": (95, [("r", "a", "c")] * 9)}[source]

    class Makes:
        def children(self, repair, judge, source):
            return {"draft": ["right", "same", "broken"], "right": ["righter"]}.get(source, [])
    kept = solver.repaired(Makes(), Ranked(), "draft", ["forms"], 1, 1)
    assert kept == [(0, 90, "right"), (1, 30, "draft")]
    # a second level repairs the best child, not the candidate again
    assert [row[2] for row in solver.repaired(Makes(), Ranked(), "draft", ["forms"], 1, 2)] == ["right", "righter", "draft"]


def test_the_climb_takes_the_statement_the_judge_likes_best(solver):
    judge = Judge()
    judge.scores = {"base": 40, "base+0x1": 60, "base+0x3": 20, "base+0x3+0x1": 5, "base+0x3+0x3": 30, "base+0x3+0x1+0x1": 5}
    climbed = solver.climb(Library([], []), judge, "base", solver.time.monotonic() + 60, lambda *_: None)
    assert climbed == (5, "base+0x3+0x1")
    assert solver.climb(Library([], []), judge, "base", 0, lambda *_: None) == (40, "base")  # no time left


def test_settle_solves_again_after_a_climb(solver, monkeypatch):
    judge = Judge()
    judge.scores = {"a": 40}
    solved, climbed = {"a": (30, "b"), "c": (0, "d")}, {"b": (20, "c")}
    monkeypatch.setattr(solver, "starts", lambda library, source, name: [source])
    monkeypatch.setattr(solver, "descend", lambda library, dumps, judge, source, limit, rounds: solved.get(source, (None, None)))
    monkeypatch.setattr(solver, "climb", lambda library, judge, source, until: climbed[source])
    assert solver.settle(None, None, judge, "a", 24, 2, 60) == (0, "d")


def test_the_search_goes_through_worse_steps_and_keeps_the_best(solver):
    class Two(Judge):
        """0 only with the fence and the test together, each alone worse than the start."""
        header, compiler = "", {"flags": []}

        def score(self, source):
            return {"base": 20, "base+0x1": 40, "base!": 45, "base+0x1!": 0, "base!+0x1": 0}.get(source)

    class Both(Library):
        def call(self, name, *args):
            if name == "never.moves":
                return [args[0] + "!"]
            return None if name.endswith(".moves") else super().call(name, *args)

        def children(self, repair, judge, source):
            return [source + "?"]
    library, judge = Both([], []), Two()
    moves = solver.Moves(library, judge, ["never", "rule:x"])
    assert moves.of("never", "base") == ["base!"]
    assert moves.of("rule:x", "base") == ["base?"]  # no `moves` of its own: what the module offers a draft
    score, source = solver.search(moves, judge, "base", 20, 1, lambda *_: None)
    assert score == 0 and source in ("base+0x1!", "base!+0x1")
    assert solver.search(moves, judge, "base", 0, 1, lambda *_: None) == (20, "base")


def test_the_search_can_take_a_fence_or_a_dead_test_away(solver):
    class Draws:
        def __init__(self, pick):
            self.pick = pick

        def random(self):
            return 0.0

        def choice(self, options):
            return options[self.pick]
    source = "do { a = b; } while (0); if ((u16)(u32) x & 0x20000) x = 0; if (x & 3) y = 1;"
    moves = solver.Moves(None, None, [])
    assert moves.draw(source, Draws(0)) == "a = b; if ((u16)(u32) x & 0x20000) x = 0; if (x & 3) y = 1;"
    assert moves.draw(source, Draws(-1)) == "do { a = b; } while (0); ; if (x & 3) y = 1;"
