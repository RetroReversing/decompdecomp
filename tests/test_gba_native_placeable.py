"""Which files of a native GBA port can be linked, and why the rest can't."""
from decompnet.consoles.gba.native.pipeline import placeable


def test_a_file_left_out_for_a_call_says_which():
    files = {"reads": {"data": ["lost"], "calls": []}, "calls": {"data": [], "calls": ["gone"]},
             "fine": {"data": ["here"], "calls": ["there"]}}
    linked, unplaced = placeable(files, {"reads", "calls", "fine"}, {"lost", "gone"})
    assert linked == {"fine"}
    assert unplaced == {"reads": ["lost"], "calls": ["gone"]}
