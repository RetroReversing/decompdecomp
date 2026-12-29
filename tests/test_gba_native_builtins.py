"""A call the original compiler wrote in line is one the native port supplies itself."""
from decompnet.consoles.gba.native.place import Placement


def _placed(functions):
    files = {"c": {"defines": [], "calls": ["abs"], "data": {}, "signatures": {}}}
    return Placement(files, functions, lambda name: None, lambda address: None, b"")


def test_abs_with_no_function_of_that_name_is_supplied():
    assert _placed([]).supplied["abs"] == ("runtime", "abs")


def test_a_games_own_abs_wins():
    own = {"name": "abs", "vram": 0x08000100, "size": 4, "thumb": True, "code": b"", "status": "open"}
    assert "abs" not in _placed([own]).supplied
