"""Functions between two known ones are listed though nothing calls them, when the gap, or the run of code it starts with, is explained."""
import struct

import yaml

from decompnet.arch.mips_gap_bodies import between, ends_here, reads_unset_register, single_return_extent
from decompnet.consoles.n64 import code, emulator, runtime_staging
from decompnet.rom.split import Segment

BASE = 0x80001000
JR, NOP = 0x03E00008, 0
GETTER = [0x8C820004, JR, NOP]           # lw $v0, 4($a0)
SETTER = [JR, 0xAC850004]                # sw $a1, 4($a0) in the delay slot
FRAMED = [0x27BDFFE8, 0xAFBF0014, 0x0C000400, NOP, 0x8FBF0014, JR, 0x27BD0018]
# nine instructions GCC scheduled before the frame
LATE = [0x24020001]*9 + FRAMED
# a switch through a table base kept in a saved register
SWITCH = [0x27BDFFE0, 0xAFB00010, 0xAFBF0014, 0x3C108002, 0x00041080, 0x00501021, 0x8C420000, 0x00400008, NOP,
          0x10000002, 0x24020001, 0x24020002, 0x8FBF0014, 0x8FB00010, JR, 0x27BD0020]


def packed(*bodies, big=True):
    words = [word for body in bodies for word in body]
    return struct.pack(('>' if big else '<')+f'{len(words)}I', *words)


def sizes(found):
    return [end-start for start, end, _ in found]


def test_a_chain_of_uncalled_bodies_is_listed_one_by_one():
    for big in (True, False):
        data = packed(GETTER, SETTER, LATE, SWITCH, GETTER, big=big)
        found = between(data, 0, len(data), BASE, big_endian=big)
        assert sizes(found) == [12, 8, 64, 64, 12]
        assert [address for _, _, address in found] == [BASE, BASE+12, BASE+20, BASE+84, BASE+148]


def test_an_unexplained_word_keeps_the_functions_in_front_of_it_and_nothing_after():
    for odd in ([0x7000003F], [0x3F800000], [0x24020001, 0x7000003F]):
        data = packed(GETTER, [NOP], odd, GETTER, SETTER)  # (past a 16-byte boundary, so not alignment)
        assert between(data, 0, len(data), BASE) == [(0, 12, BASE)]
        data = packed(odd, [NOP]*3, GETTER)
        assert between(data, 0, len(data), BASE) == []


def test_a_neighbour_listed_wrongly_does_not_discard_the_bodies_before_it():
    # The last row is only the final `jr ra; nop` of the function in front of it, which so runs past the gap.
    for big in (True, False):
        data = packed(GETTER, SETTER, GETTER, big=big)
        assert between(data, 0, len(data)-8, BASE, big_endian=big) == [(0, 12, BASE), (12, 20, BASE+12)]


def test_a_part_of_a_gap_takes_nothing_from_the_data_after_the_code():
    loop = [0x1000FFFF, NOP]  # a word of data that reads as a branch to itself: closed, and never returns
    pointers = [0x80001000, 0x80001004]
    for data in (packed(GETTER, loop, pointers), packed(GETTER, [NOP]*8, SETTER, pointers)):
        assert between(data, 0, len(data), BASE) == [(0, 12, BASE)]


def test_a_function_that_can_go_on_into_the_gap_does_not_end_there():
    for words in (GETTER, SETTER, FRAMED, GETTER+[NOP, NOP], [0x08000400, NOP]):
        data = packed(words, GETTER)
        assert ends_here(data, 0, 4*len(words), len(data))
    early = [0x10800003, NOP, JR, NOP]  # beqz $a0 to the word after this return
    for words in ([0x8C820004], [0x8C820004, JR], early):
        data = packed(words, GETTER)
        assert not ends_here(data, 0, 4*len(words), len(data))


def test_leftover_bytes_before_a_16_byte_boundary_are_not_a_function():
    # `ll` through $s2, a store through $t0 and small numbers all decode, and none of them opens a function.
    for filler in (0xC2433FBE, 0xAD020000, 0x00000002):
        data = packed(GETTER, [filler], SETTER)
        assert between(data, 0, len(data), BASE) == [(0, 12, BASE), (16, 24, BASE+16)]
        assert between(data, 0, len(data), BASE, entries=[BASE+12]) == [(0, 12, BASE)]
    assert not reads_unset_register(packed([0x27BDFFE8, 0xAFB00010]), 0, 8)


def test_an_address_something_enters_is_never_inside_a_body():
    data = packed(GETTER, LATE)
    assert sizes(between(data, 0, len(data), BASE, entries=[BASE+12])) == [12, 64]
    assert between(data, 0, len(data), BASE, entries=[BASE+4]) == []


def test_an_unread_switch_needs_one_frame_one_return_and_its_branches_inside():
    data = packed(SWITCH)
    assert single_return_extent(data, 0, len(data), BASE) == len(data)
    outside = list(SWITCH)
    outside[9] = 0x10000020
    direct = list(SWITCH)
    direct[7] = NOP
    unbalanced = SWITCH[:-1]+[0x27BD0018]
    for words in (outside, direct, unbalanced, SWITCH[:-2]):
        data = packed(words)
        assert single_return_extent(data, 0, len(data), BASE) is None


def test_gaps_inside_and_between_an_overlays_code_segments_are_both_filled():
    data = packed(GETTER, GETTER, SETTER, GETTER, GETTER, SETTER, GETTER)
    # The first three share a segment; the later gap lies between two segments of the same bank.
    known = [(0, 12, BASE), (32, 44, BASE+32), (64, 76, BASE+64)]
    one, two = Segment('one', 0, 44, BASE, 'slot'), Segment('two', 64, 76, BASE+64, 'slot')
    find = lambda *segments: code._bodies_between_functions(data, segments, known, lambda _: None)
    assert find(one, two) == [(12, 24, BASE+12), (24, 32, BASE+24), (44, 56, BASE+44), (56, 64, BASE+56)]
    # Another scope, or another bank's code in between, says nothing about these bytes.
    assert find(one, Segment('two', 64, 76, BASE+64, 'other')) == [(12, 24, BASE+12), (24, 32, BASE+24)]
    assert find(one, Segment('odd', 48, 60, 0x80200000, 'slot'), two) == [(12, 24, BASE+12), (24, 32, BASE+24)]


def test_a_function_that_outgrew_its_segment_still_bounds_a_gap():
    data = packed(GETTER, [0x24020001], GETTER, SETTER, GETTER)
    known = [(0, 12, BASE), (12, 28, BASE+12), (36, 48, BASE+36)]
    one, late, last = (Segment('one', 0, 12, BASE, 'slot'), Segment('late', 16, 28, BASE+16, 'slot'),
                       Segment('last', 36, 48, BASE+36, 'slot'))
    find = lambda *segments: code._bodies_between_functions(data, segments, known, lambda _: None)
    # A repair started the middle row four bytes early, and then: its segment left where it was, or none at all.
    for segments in ((one, late, last), (one, last)):
        assert find(*segments) == [(28, 36, BASE+28)]


def test_the_rest_of_a_function_listed_too_short_is_not_a_function():
    data = packed([0x8C820004], SETTER, SETTER, GETTER)
    known = [(0, 4, BASE), (20, 32, BASE+20)]  # the first row stops before its `jr ra`
    segment = Segment('one', 0, len(data), BASE, 'slot')
    assert code._bodies_between_functions(data, [segment], known, lambda _: None) == []


def test_the_search_for_missing_code_stages_both_kinds(tmp_path, monkeypatch):
    data = bytes(0x1000)+packed(GETTER, GETTER, GETTER, SETTER, SETTER, SETTER)+bytes(0x100)
    segment = lambda name, start: {'name': name, 'type': 'code', 'start': start, 'vram': 0x80000000+start,
                                   'subsegments': [[start, 'c', name]]}
    config = tmp_path/'game.yaml'
    config.write_text(yaml.safe_dump({'segments': [segment('one', 0x1000), {'type': 'bin', 'start': 0x1024},
                                                   segment('two', 0x1034), {'type': 'bin', 'start': 0x103C},
                                                   [len(data)]]}))
    known = [(0x1000, 0x100C, 0x80001000), (0x1018, 0x1024, 0x80001018), (0x1034, 0x103C, 0x80001034)]
    monkeypatch.setattr(code, 'complete_gaps', lambda *a, **kw: [])
    monkeypatch.setattr(emulator, 'installed', lambda: None)
    monkeypatch.setattr(runtime_staging, 'verify', lambda *a, **kw: True)
    found = code.missed_functions(config, data, log=lambda *_: None, known_functions=known)
    assert sorted(found) == [(0x100C, 0x1018, 0x8000100C), (0x1024, 0x102C, 0x80001024), (0x102C, 0x1034, 0x8000102C)]


def test_a_body_seen_running_at_another_address_outranks_its_neighbours(tmp_path, monkeypatch):
    data = bytes(0x1000)+packed(GETTER, GETTER, GETTER)+bytes(0x100)
    config = tmp_path/'game.yaml'
    config.write_text(yaml.safe_dump({'segments': [
        {'name': 'one', 'type': 'code', 'start': 0x1000, 'vram': 0x80001000, 'subsegments': [[0x1000, 'c', 'one']]},
        {'type': 'bin', 'start': 0x100C},
        {'name': 'two', 'type': 'code', 'start': 0x1018, 'vram': 0x80001018, 'subsegments': [[0x1018, 'c', 'two']]},
        {'type': 'bin', 'start': 0x1024}, [len(data)]]}))
    known = [(0x1000, 0x100C, 0x80001000), (0x1018, 0x1024, 0x80001018)]
    ran = (0x100C, 0x1018, 0x80200000)
    monkeypatch.setattr(code, 'complete_gaps', lambda *a, **kw: [])
    monkeypatch.setattr(emulator, 'installed', lambda: None)
    monkeypatch.setattr(runtime_staging, 'verify', lambda *a, **kw: True)
    assert code.missed_functions(config, data, log=lambda *_: None, known_functions=known,
                                 executed_bodies=[ran]) == [ran]
