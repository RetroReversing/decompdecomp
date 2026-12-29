"""Rogue Squadron 1.0 against a repository that matches Rev A (forks/rs_unit.py), on homemade code."""

import hashlib

from decompnet.forks import rs_unit, wrapkit

JR_RA, NOP = 0x03E00008, 0
CALL = 0x0C000000  # jal, its target left to the linker


def function(name, words, relocs=None, unit="matching/main/a", offset=0):
    return rs_unit.Function(unit, name, offset, list(words), relocs or {})


def test_padding_is_dropped_but_a_delay_slot_is_not():
    assert function("f", [0x24020001, JR_RA, NOP, NOP, NOP]).words == [0x24020001, JR_RA, NOP]
    loop = [0x24020001, 0x08000000, NOP]  # an endless loop ends in a jump and its empty slot
    assert function("f", loop).words == loop


def test_a_function_is_found_whatever_the_linker_filled_in():
    built = function("f", [0x27BDFFF8, CALL, JR_RA, 0x27BD0008], {1: (rs_unit.R_26, "g")})
    other = function("g", [0x24020002, JR_RA, NOP])
    image = [NOP, 0x27BDFFF8, CALL | 0x40, JR_RA, 0x27BD0008, 0x24020002, JR_RA, NOP]
    units = [rs_unit.Unit("matching/main/a", "a.c", [built, other], {})]
    rs_unit.locate(units, image)
    assert (built.rom, other.rom) == (1, 5)


def test_only_as_many_functions_as_are_missing_fill_a_gap():
    image = [0x24020001, JR_RA, NOP, 0x24020002, JR_RA, NOP]
    assert rs_unit.split(image, 0, 6, 2) == [(0, 3), (3, 6)]
    assert rs_unit.split(image, 0, 6, 1) is None


def test_another_constant_is_not_a_match():
    words = [0x3C020000, 0x8C420000, JR_RA, NOP]  # lui/lw of the file's read-only data
    relocs = {0: (rs_unit.R_HI16, ".rodata"), 1: (rs_unit.R_LO16, ".rodata")}
    built = function("f", words, relocs)
    built.rom = 0
    unit = rs_unit.Unit("matching/main/a", "a.c", [built], {".rodata": b"\x40\xa0\x51\xec"})
    image = [0x3C028000, 0x8C420410, JR_RA, NOP]
    rom = bytearray(0x2000)
    rom[0x1010:0x1014] = b"\x40\xa0\x00\x00"  # 0x80000410 is 0x1010 in the cartridge
    rs_unit.check([unit], image, bytes(rom), {"main": rs_unit.MAIN})
    assert built.rom is None and built.changed


def test_the_first_release_settings_name_each_file_once():
    files = [name for names in rs_unit.V10.values() for name in names.split()]
    assert len(files) == len(set(files))
    for variant in rs_unit.V10:
        made = rs_unit.profile({"asn64": True}, variant)
        assert made["cc"] == "kmc" and made["asn64"] and "-funsigned-char" in made["cc_flags"]
    assert all("override CC_WRAP" in line and " cc kmc_" in line for line in rs_unit.overrides())


def test_both_releases_are_accepted_and_only_the_first_is_measured_by_the_app(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text(f"MD5: {wrapkit._RS_REV_A}\n", encoding="utf-8")
    assert wrapkit.digests(tmp_path) == {wrapkit._RS_REV_A, wrapkit._RS_V10}
    assert not wrapkit.first_release(tmp_path)
    (tmp_path / "baserom.z64").write_bytes(b"cartridge")
    monkeypatch.setattr(wrapkit, "_RS_V10", hashlib.md5(b"cartridge").hexdigest())
    assert wrapkit.first_release(tmp_path)
    assert wrapkit.commands(tmp_path, 4)[-1][-1].endswith("rs_unit.py")

    (tmp_path / "README.md").write_text(f"MD5: {'0' * 32}\n", encoding="utf-8")
    assert wrapkit.digests(tmp_path) == {"0" * 32} and not wrapkit.first_release(tmp_path)
