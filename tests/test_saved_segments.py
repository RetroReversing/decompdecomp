"""A project's saved segments are read by every version of the app (rom/split.saved_segments)."""
from decompnet.rom import split


def test_a_segment_with_a_key_this_version_does_not_know_is_still_read():
    """A crash report: "Segment.__init__() got an unexpected keyword argument" ended a game's export."""
    saved = {"name": "main", "rom_start": 0x1000, "rom_end": 0x2000, "vram": 0x80000400}
    cfg = {"segments": [saved, {**saved, "name": "bank", "exclusive_ram_id": "banks", "later": 1}]}
    assert split.saved_segments(cfg) == [split.Segment("main", 0x1000, 0x2000, 0x80000400),
                                         split.Segment("bank", 0x1000, 0x2000, 0x80000400, "banks")]
