"""Many variants of one function compiled in one file (batch_judge.py, grid.py --batch): a shortlist by unlinked bytes,
and only what the judge itself then scores is reported."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import asm_allowance, batch_judge, compiler, toolchains

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts"
FUNCTION = "int f(int a)\n{\n    return g(a) + 1;\n}\n"
PREFIX = "extern int g(int);\n"


def load(name):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(f"skill_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_variants_share_a_unit_renamed_and_the_others_stand_alone():
    sources = [PREFIX + FUNCTION, PREFIX + FUNCTION.replace("+ 1", "+ 2"), "int h;\n" + FUNCTION,
               PREFIX + FUNCTION + "int tail;\n", PREFIX + "int f(int a) { return a ? f(a - 1) : 0; }\n"]
    found = list(batch_judge.units(sources, "f"))
    assert [indexes for indexes, text, _ in found if text is None] == [[3], [4]]
    shared = {tuple(indexes): (text, names) for indexes, text, names in found if text}
    text, names = shared[0, 1]
    assert names == ["f__v0", "f__v1"] and text.count(PREFIX) == 1
    assert "int f__v0(int a)" in text and "int f__v1(int a)" in text
    assert shared[2,][1] == ["f__v2"]


def test_a_unit_holds_at_most_sixty_variants():
    sources = [PREFIX + FUNCTION.replace("+ 1", f"+ {i}") for i in range(130)]
    assert [len(indexes) for indexes, _, _ in batch_judge.units(sources, "f")] == [60, 60, 10]


def test_distance_lets_a_relocated_word_stand_for_what_the_link_wrote():
    mine = batch_judge.halfwords(b"\x01\x02\xff\xff\xff\xff\x03\x04", [2])
    assert mine == [b"\x01\x02", b"R", b"R", b"\x03\x04"]
    linked = batch_judge.halfwords(b"\x01\x02\x10\xf0\x2a\xf8\x03\x04", ())
    assert batch_judge.distance(mine, linked) == 0
    assert batch_judge.distance(mine, linked[:-1] + [b"\x05\x06"]) == 1
    assert batch_judge.distance(mine, linked + [b"\x05\x06"]) == 1


@pytest.mark.skipif(not (toolchains.installed("agbcc") and toolchains.installed("arm-gnu")), reason="needs agbcc")
def test_the_right_variant_is_at_distance_zero_and_a_broken_one_does_not_sink_the_rest(tmp_path, monkeypatch):
    flags = ["-mthumb-interwork", "-O2"]
    built = compiler.compile_source(
        batch_judge_config(tmp_path, flags), "", PREFIX + FUNCTION)
    code, relocations = batch_judge.functions(built.obj, ["f"])["f"]
    linked = bytearray(code)
    for offset, _, _ in relocations:
        linked[offset:offset + 4] = b"\x10\xf0\x2a\xf8"
    net = SimpleNamespace(_context=lambda *_: {"header": ""},
                          _target_obj=lambda *_: SimpleNamespace(code=bytes(linked)))
    monkeypatch.setattr(asm_allowance, "limit", lambda *_: None)
    fn = {"name": "f", "unit": "", "meta": None, "vram": None}
    sources = [PREFIX + FUNCTION, PREFIX + FUNCTION.replace("+ 1", "+ 2"), PREFIX + FUNCTION.replace("+ 1", "+ nothing"),
               PREFIX + FUNCTION.replace("+ 1", "+1")]
    got = batch_judge.shortlist(net, {"id": 1, "root": str(tmp_path)}, fn, "agbcc", flags, sources)
    assert got[0][0] == 0 and got[1][0] > 0 and got[2] == [None, None]
    assert got[3] == got[0]  # the same code: one judge call scores both


def batch_judge_config(tmp_path, flags):
    from decompnet.project import compiler_config
    return compiler_config(tmp_path, {"compiler": {"toolchain": "agbcc", "flags": flags}})


class Stub:
    """A judge whose `batch` puts the sources in its own order, and whose verdict is what grid may report."""
    judged = []

    def batch(self, sources):
        out = []
        for source in sources:
            if "broken" in source:
                out.append((None, None))
            else:
                # "b" looks exact but the judge says it isn't; "c" compiles to what "a" does
                out.append({"a": (0, "A"), "b": (0, "B"), "c": (0, "A"), "d": (3, "D"), "e": (9, "E")}[source[-2]])
        return out

    def judge(self, source, diff=False, rows=None):
        Stub.judged.append(source[-2])
        return {"score": {"a": 0, "b": 40, "d": 5, "e": 7}[source[-2]], "code": source[-2]}

    def close(self):
        pass


def test_grid_batch_reports_only_the_judges_scores_and_judges_one_of_each_output():
    grid = load("grid")
    template = grid.Template("x = /*{*/a/*|*/b/*|*/c/*|*/d/*|*/e/*|*/broken/*}*/;")
    Stub.judged = []
    results, error = grid.batch_search(template, Stub, jobs=2, top=3)
    assert error is None and sorted(Stub.judged) == ["a", "b", "d"]  # "e" is outside the shortlist, "c" is "a"'s code
    assert results == [(0, "alt1=1"), (0, "alt1=3"), (5, "alt1=4"), (40, "alt1=2")]
    assert grid.batch_search.judged == 3 and grid.batch_search.failed == 1
