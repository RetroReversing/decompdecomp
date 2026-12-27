"""Recorded functions inside a data range are declared as code in a staged split."""

from decompnet.rom.reviewed import declare_entries_in_data


def config():
    return {'segments': [{'name': 'main', 'type': 'code', 'start': 0x1000, 'vram': 0x80000000, 'subsegments': [
        [0x1000, 'c', 'first'], [0x1100, 'rodata', 'table'], [0x1300, 'c', 'last']]}, [0x1400]]}


def row(lo, size):
    return {'rom_offset': lo, 'size': size, 'vram': 0x80000000 + lo - 0x1000}


def test_adjacent_functions_in_data_are_declared_and_the_rest_stays_data():
    before = config()
    subs = declare_entries_in_data(before, [row(0x1210, 16), row(0x1200, 16), row(0x1000, 0x100)])['segments'][0][
        'subsegments']
    assert [(s[0], s[1]) for s in subs] == [(0x1000, 'c'), (0x1100, 'rodata'), (0x1200, 'c'), (0x1210, 'c'),
                                             (0x1220, 'rodata'), (0x1300, 'c')]
    assert before == config()


def test_a_function_of_another_mapping_changes_nothing():
    other = {**row(0x1200, 16), 'vram': 0x80100000}
    assert declare_entries_in_data(config(), [other]) == config()


def test_an_archived_row_does_not_block_the_data_that_replaced_it():
    from decompnet.rom.export import _export_segments

    segments = {'segments': [{'name': 'main', 'type': 'code', 'start': 0x1000, 'vram': 0x80000000, 'subsegments': [
        [0x1000, 'c', 'first'], [0x1010, 'rodata', 'ucode'], [0x1100, 'c', 'last']]}, [0x1200]]}
    tail = {'name': 'tail', 'rom_offset': 0x100C, 'vram': 0x8000000C, 'size': 0x200, 'meta': None, 'gone_mark': 1}
    _export_segments(segments, [tail])
