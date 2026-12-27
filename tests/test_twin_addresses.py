"""Addresses a donor's C writes as numbers (app/twin_addresses.py). Synthetic code: no game, no toolchain."""
from decompnet.app.twin_addresses import moved
from decompnet.app.twins import Print

PAIRS = [(0x04000208, 0x04000208), (0x03001A90, 0x03003190)]


def test_a_written_address_moves_and_a_hardware_register_stays():
    """Dogz's sub_0800185C, one word short of Catz's identical function."""
    source = 'void f(void) {\n    *(volatile s16 *)0x04000208 = 0;\n    base = (s8 *)0x03001A90;\n    base[6] = 0;\n}\n'
    assert moved(source, PAIRS) == source.replace('0x03001A90', '0x03003190')


def test_suffixes_decimals_and_comments():
    assert moved('x = 0x3001a90u;', PAIRS) == 'x = 0x03003190u;'
    assert moved(f'x = {0x03001A90}U;', PAIRS) == f'x = {0x03003190}U;'
    assert moved('/* 0x03001A90 */ s = "0x03001A90"; D_03001A90 = 1;', PAIRS) == \
        '/* 0x03001A90 */ s = "0x03001A90"; D_03001A90 = 1;'  # names are rom_renames's


def test_swapped_addresses_are_moved_at_once():
    assert moved('f(0x03000010, 0x03000020);', [(0x03000010, 0x03000020), (0x03000020, 0x03000010)]) == \
        'f(0x03000020, 0x03000010);'


def test_an_address_that_is_two_in_the_target_stays():
    source = 'f(0x03000010, 0x03000010);'
    assert moved(source, [(0x03000010, 0x03000020), (0x03000010, 0x03000030)]) == source


def test_a_base_moves_with_the_fields_read_from_it():
    source = 'x = ((Foo *)0x03001000)->a + ((volatile Foo *)(0x03001000))->b;'
    assert moved(source, [(0x03001004, 0x03002004), (0x03001008, 0x03002008)]) == source.replace('0x03001000', '0x03002000')
    # its fields moved apart, or it is a plain number near an address: nothing says where it went
    assert moved(source, [(0x03001004, 0x03002004), (0x03001008, 0x03002010)]) == source
    assert moved('x = 0x03001000;', [(0x03001004, 0x03002004)]) == 'x = 0x03001000;'


def test_a_thumb_function_pointer_keeps_its_low_bit():
    assert moved('p = (void (*)(void))0x08003B91;', [(0x08003B90, 0x08003B64)]) == 'p = (void (*)(void))0x08003B65;'


def test_small_numbers_are_never_addresses():
    assert moved('x = 0x100;', [(0x100, 0x200)]) == 'x = 0x100;'


def test_a_transfer_in_every_path_goes_through_it():
    """twin_drafts is the plain-data entry: the donor's number address becomes the target's."""
    from types import SimpleNamespace

    from decompnet.app import twin_drafts

    relocs = lambda address: f'[[8, 2, {address}]]'  # noqa: E731
    code = bytes(12)
    donor = {'name': 'sub_A', 'target': code, 'relocs': relocs(0x03001A90), 'matched_source': 'void sub_A(void) { *(s8 *)0x03001A90 = 0; }'}
    target = {'name': 'sub_B', 'target': code, 'relocs': relocs(0x03003190)}
    syms = SimpleNamespace(by_addr={}, by_name={}, starts=[])
    a, b = Print('k', [], 12, [0x03001A90]), Print('k', [], 12, [0x03003190])
    out = twin_drafts.transplant(donor, target, syms, a, b, [], [], '', '', False, syms_b=syms)
    assert out and out[-1] == 'void sub_B(void) { *(s8 *)0x03003190 = 0; }'
