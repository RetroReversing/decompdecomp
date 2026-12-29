from decompnet.consoles.n64 import jump_mapping


def _j(target):
    return (2 << 26 | (target & 0x0FFFFFFF) >> 2).to_bytes(4, 'big')


def _image(target):
    """A range at ROM 0x2000 whose two `j` words name `target` + 8, after a neighbour at ROM 0x1000."""
    image = bytearray(0x3000)
    for pos in (0x2000, 0x2010):
        image[pos:pos + 4] = _j(target + 8)
    return bytes(image)


NEIGHBOUR = (0x1000, 0x2000, 0x80200000)  # ROM 0x2000 lies at 0x80201000 on its mapping
WRONG = (0x2000, 0x3000, 0x80001400)


def test_range_moves_to_the_mapping_its_jumps_name():
    found, moved = jump_mapping.proven(_image(0x80201000), [WRONG], [NEIGHBOUR], lambda *_: None)
    assert found == [(0x2000, 0x3000, 0x80201000)] and moved == {0x2000}


def test_range_whose_jumps_stay_inside_it_is_left():
    found, moved = jump_mapping.proven(_image(0x80001400), [WRONG], [NEIGHBOUR], lambda *_: None)
    assert found == [WRONG] and not moved


def test_jumps_no_mapping_explains_move_nothing():
    found, moved = jump_mapping.proven(_image(0x80300000), [WRONG], [NEIGHBOUR], lambda *_: None)
    assert found == [WRONG] and not moved
