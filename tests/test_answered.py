"""The check `repair_queue.py add` runs first (.claude/skills/match-function/scripts/answered.py)."""
import importlib.util
import types
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Judge:
    slug = "demo"

    def __init__(self, scores, draft=""):
        self.scores, self.draft = scores, draft

    def score(self, source):
        return self.scores.get(source)

    def ask(self, request):
        assert request["op"] == "brief"
        return {"draft": self.draft}


def prover(children, clock=None):
    """prove_chain's surface: every child of a source, then the best that improves."""
    def prove(source, generate, score, families, steps, **more):
        best = score(source)
        for _ in range(steps):
            found = [(value, child) for _, child in generate(source) if (value := score(child)) is not None]
            if not found or min(found)[0] >= best:
                break
            best, source = min(found)
        return source, best, []

    def generator(judge, name):
        def generate(source):
            if clock:
                clock.now += 100
            return children.get(source, [])
        return generate

    return types.SimpleNamespace(prove=prove, generator=generator, tolerant=lambda call, refused, log=print: call)


def test_a_chain_from_a_fresh_draft_answers_and_names_its_families():
    answered = load("answered")
    judge = Judge({"mine": 90, "after": 0, "draft": 200, "one": 100, "two": 0}, draft="draft")
    children = {"draft": [("first", "one")], "one": [("second", "two")]}
    answer, _ = answered.check(judge, "f", "mine", "after", prover=prover(children))
    assert answer == ("first then second from a fresh draft", 0, "two")


def test_before_c_is_tried_when_the_draft_leads_nowhere_and_a_near_miss_is_enough_for_a_near_miss():
    answered = load("answered")
    judge = Judge({"mine": 90, "after": 30, "draft": 200, "kid": 25}, draft="draft")
    answer, notes = answered.check(judge, "f", "mine", "after", prover=prover({"mine": [("fam", "kid")]}))
    assert answer == ("fam from before.c", 25, "kid") and "a fresh draft (200): 1 variants judged" in notes[0]


def test_a_before_that_is_already_exact_is_not_an_answer():
    answered = load("answered")
    judge = Judge({"mine": 0, "after": 0})
    answer, notes = answered.check(judge, "f", "mine", "after", prover=prover({}))
    assert answer is None and notes == ["before.c already scores 0"]


def test_the_time_bound_ends_the_search_and_says_so():
    answered = load("answered")
    clock = types.SimpleNamespace(now=0)
    judge = Judge({"mine": 90, "kid": 0})
    answer, notes = answered.check(judge, "f", "mine", seconds=10, clock=lambda: clock.now,
                                   prover=prover({"mine": [("fam", "kid")]}, clock))
    assert answer is None and "time spent" in notes[-1]


def test_an_ido_function_is_judged_under_the_instruction_set_its_target_shows():
    answered = load("answered")
    words = (0x8C820000, 0x00000000, 0x24420001, 0x03E00008, 0x00000000)  # lw; a nop before the value is used: MIPS I
    target = b"".join(word.to_bytes(4, "big") for word in words).hex()
    compiler = {"toolchain": "ido-7.1", "flags": ["-O2", "-mips2"]}
    judge = types.SimpleNamespace(arch="mips", big_endian=True, compiler=compiler, request={"function": {"target": target}})
    answered.shown_isa(judge)
    assert judge.compiler["flags"] == ["-O2", "-mips1"] and compiler["flags"] == ["-O2", "-mips1"]
