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


class Twins(Judge):
    """A judge that also scores a source under another compiler profile."""

    def __init__(self, scores, under, draft=""):
        super().__init__(scores, draft)
        self.under = under

    def score_under(self, source, toolchain, flags):
        return self.under.get((source, toolchain, tuple(flags)))


OTHER = [("ido-5.3", ["-O2", "-mips1"]), ("ido-7.1", ["-O2", "-mips2"])]


def test_after_c_that_is_exact_under_another_profile_is_answered_and_the_profile_named():
    answered = load("answered")
    judge = Twins({"mine": 90, "after": 815}, {("after", "ido-5.3", ("-O2", "-mips1")): 0})
    (how, score, source), notes = answered.check(judge, "f", "mine", "after", twins=OTHER, prover=prover({}))
    assert (score, source) == (0, "after")
    assert "ido-5.3 -O2 -mips1" in how and "it scores 815" in how
    assert "suggest(function='f', compiler='ido-5.3', flags='-O2 -mips1'" in notes[-1] and "never a range" in notes[-1]


def test_without_after_c_the_before_c_is_compiled_under_the_other_profiles():
    answered = load("answered")
    judge = Twins({}, {("mine", "ido-7.1", ("-O2", "-mips2")): 0})
    answer, _ = answered.check(judge, "f", "mine", twins=OTHER, prover=prover({}))
    assert answer[2] == "mine" and "does not compile" in answer[0]


def test_only_closer_under_another_profile_is_said_and_the_search_goes_on():
    answered = load("answered")
    judge = Twins({"mine": 90, "after": 815, "kid": 100}, {("after", "ido-5.3", ("-O2", "-mips1")): 40,
                                                           ("after", "ido-7.1", ("-O2", "-mips2")): 900,
                                                           ("mine", "ido-5.3", ("-O2", "-mips1")): 0})
    answer, notes = answered.check(judge, "f", "mine", "after", twins=OTHER, prover=prover({"mine": [("fam", "kid")]}))
    assert answer is None  # before.c is not tried when there is an after.c
    assert any("after.c scores 40 with ido-5.3 -O2 -mips1" in note and "scores 815" in note for note in notes)
    assert any("before.c (90): " in note and "variants judged" in note for note in notes)


def test_c_already_exact_under_its_own_settings_is_not_compiled_elsewhere():
    answered = load("answered")
    judge = Judge({"mine": 90, "after": 0})  # (no score_under: it must not be asked)
    answer, _ = answered.check(judge, "f", "mine", "after", twins=OTHER, prover=prover({}))
    assert answer is None


def test_the_profiles_tried_are_the_other_ido_version_and_the_level_of_a_mixed_compiler():
    from decompnet.app import opt_levels
    flags = ["-O2", "-G", "0", "-mips1"]
    words = [0x8C880000, 0, 0x01000821]  # lw $t0; nop; a use of it: -mips1, so the set is settled
    assert opt_levels.twin_profiles("ido-7.1", flags, words) == [("ido-5.3", flags)]
    other = ["-O2", "-G", "0", "-mips2"]
    assert opt_levels.twin_profiles("ido-5.3", flags, []) == [("ido-7.1", flags)]
    assert ("agbcc", ["-Os"]) in opt_levels.twin_profiles("agbcc", ["-O2"], [])
    assert opt_levels.twin_profiles("gcc-2.7.2-kmc", other, words) == []
