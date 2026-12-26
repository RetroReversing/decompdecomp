"""Which instruction of one build of a source is which of another (`twin_evidence.rebuilt`)."""
from decompnet.app import twin_evidence

# lbu, bnez, lw, addiu, sb, sw: a loop the function has twice, the second with something between
LOOP = [0x90E20000, 0x14400003, 0x8CE20004, 0x24420002, 0xA0EA0000, 0xACE20004]


def test_two_builds_of_a_source_line_up_in_order():
    """Of a loop written twice the longest run alike was the second for the first, and most instructions had no line."""
    middle, more = [0x2C620002, 0x10400002, 0x00001021], [0x30A20001, 0x01485025]
    one = [*LOOP, 0x00031842, *middle, *LOOP, *more, 0x00031842]
    other = [*LOOP, *more, 0x00031842, *middle, *LOOP, 0x00031842]
    pairs = twin_evidence.rebuilt(one, other)
    assert [pairs[i] for i in range(6)] == list(range(6))
    assert [pairs[i] for i in range(10, 16)] == list(range(12, 18))
    assert list(pairs.values()) == sorted(pairs.values())
    assert twin_evidence.rebuilt(LOOP, LOOP) == {i: i for i in range(6)}
    assert twin_evidence.rebuilt([], LOOP) == {}
