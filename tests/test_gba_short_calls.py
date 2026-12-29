"""A function that passes a callee fewer arguments than it takes runs from its instructions, not its C."""
from types import SimpleNamespace

from decompnet.consoles.gba.matched import pipeline as matched
from decompnet.consoles.gba.native import lower
from decompnet.consoles.gba.native import pipeline as native

IR = """define void @caller(ptr noundef %0) {
  call void @scroll(ptr noundef %0)
  %2 = call i32 @sum(i32 noundef 1, i32 noundef 2)
  ret void
}
declare void @scroll(ptr)
declare i32 @sum(i32, i32)
"""


def test_the_native_build_reads_how_many_arguments_each_call_passes():
    module = lower.Module(IR, {"caller"})
    assert module.sites() == [["scroll", 1], ["sum", 2]]


def test_the_native_build_sets_a_short_call_aside():
    place = SimpleNamespace(canonical=lambda n: n,
                            signatures={"scroll": {"params": ["ptr", "i32", "i32"]}, "sum": {"params": ["i32", "i32"]}})
    facts = {"short": {"sites": [["scroll", 1]]}, "whole": {"sites": [["sum", 2], ["elsewhere", 0]]}}
    assert list(native.short_calls(facts, place, ["short", "whole"])) == ["short"]


def test_the_matched_build_leaves_a_short_call_to_the_rom():
    functions = [{"name": n, "vram": v} for n, v in (("caller", 0x100), ("scroll", 0x200))]
    results = {"scroll": {"params": ["ptr", "i32", "i32"], "returns": "void", "calls": []},
               "caller": {"params": ["ptr"], "returns": "void", "calls": [
                   {"address": 0x200, "callee": "scroll", "passed": ["ptr"], "result": "void", "variadic": False}]}}
    assert list(matched.short_calls(functions, results)) == ["caller"]
