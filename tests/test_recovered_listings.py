"""Listings of code recovered after the split, and the comparisons m2c writes at the end of a walk (gt64)."""
import json
import struct

from decompnet import seeds
from decompnet.rom import raw_pairs

# lui $t6, 0x8010 / lhu $t6, -0x10($t6) / lui $t7, 0x8000 / jr $ra / sw $t6, 0x14($sp)
WORDS = [0x3C0E8010, 0x95CEFFF0, 0x3C0F8000, 0x03E00008, 0xAFAE0014]
LINES = ["lui        $t6, 0x8010", "lhu        $t6, -0x10($t6)", "lui        $t7, 0x8000", "jr         $ra",
         "sw         $t6, 0x14($sp)"]
VRAM = 0x80200000
ASM = "glabel f\n" + "".join(f"/* {i * 4:X} {VRAM + i * 4:08X} {word:08X} */  {line}\n"
                            for i, (word, line) in enumerate(zip(WORDS, LINES, strict=True)))


def row(meta):
    return {"meta": json.dumps(meta), "vram": VRAM, "target": struct.pack(f">{len(WORDS)}I", *WORDS)}


def name_at(address):
    return f"D_{address:08X}", 0


def test_a_recovered_listing_names_its_address_pairs():
    named = raw_pairs.named(ASM, row({"found_after_split": True}), name_at)
    assert "lui        $t6, %hi(D_800FFFF0)\n" in named
    assert "lhu        $t6, %lo(D_800FFFF0)($t6)\n" in named
    assert "lui        $t7, 0x8000\n" in named and "sw         $t6, 0x14($sp)" in named


def test_other_listings_keep_their_numbers():
    # a split function decided for itself; a loader's module has its own relocation table
    for meta in ({}, {"found_after_split": True, "uso": {}}):
        assert raw_pairs.named(ASM, row(meta), name_at) == ASM
    annotated = ASM.replace("0x8010", "%hi(D_1)")
    assert raw_pairs.named(annotated, row({"found_after_split": True}), name_at) == annotated


def test_ido_compares_a_cursor_with_the_next_symbol_as_bytes():
    source = ("extern M2C_UNK D_800A;\nextern u8 D_800B;\nvoid f(void) {\n    u8 *var_a1;\n\n"
              "    do {\n        var_a1 += 4;\n    } while (var_a1 != &D_800A);\n"
              "    if (var_a1 == &D_800B) {\n        var_a1->unk0 = 0;\n    }\n}\n")
    out = seeds.ido_address_comparisons(source)
    assert "while ((u8 *) var_a1 != (u8 *) &D_800A)" in out
    assert "if (var_a1 == &D_800B)" in out  # the same type: left as it is
    assert seeds.ido_address_comparisons("void f(s32 a) {\n    if (a == &D_800A) {\n    }\n}\n").count("(u8 *)") == 0


def test_a_comparison_between_a_pointer_and_a_word_field_is_made_between_words():
    """IDO stops at "Unacceptable operand of == or !=": 15 of 145 open functions of one game drafted to C that didn't
    compile for it alone."""
    header = 'extern Menu *menu;\nextern s32 table;\nextern u16 *frames[2];\nvoid *current(void);\n'
    source = ('void f(u8 *arg0, s32 arg1) {\n'
              '    u8 *var_s0;\n'
              '    if ((var_s0 != arg1) && (M2C_FIELD(var_s0, s16 *, 2) != 0)) {\n'
              '    }\n'
              '    if (arg0 == M2C_FIELD(&table, s32 *, 0xC)) {}\n'
              '    if (M2C_FIELD(&table, M2C_UNK **, 4) != var_s0) {}\n'
              '    while (current() != frames) {}\n'
              '    var_s0 = (arg0 != arg1) ? arg0 : var_s0;\n'
              '    if (menu == &table) {}\n'
              '}\n')
    out = seeds.ido_pointer_comparisons(source, header)
    assert 'if (((s32) var_s0 != arg1) && (M2C_FIELD(var_s0, s16 *, 2) != 0))' in out
    assert 'if ((s32) arg0 == M2C_FIELD(&table, s32 *, 0xC))' in out
    assert 'if ((s32) M2C_FIELD(&table, M2C_UNK **, 4) != (s32) var_s0)' in out
    assert 'while ((s32) current() != (s32) frames)' in out
    assert 'var_s0 = ((s32) arg0 != arg1) ? arg0 : var_s0;' in out
    assert 'if ((s32) menu == (s32) &table)' in out


def test_a_comparison_ido_accepts_or_of_unknown_types_stays():
    header = ('extern f32 *speed;\ntypedef struct { u8 *y; s32 *other; } Record;\nextern Record record;\n'
              'extern void *anything;\nextern M2C_UNK record_word;\n')
    source = ('void f(u8 *arg0, u8 *arg1, s32 arg2) {\n'
              '    void *var_v0;\n'
              '    f32 y;\n'
              '    s32 other;\n'
              '    s32 *words;\n'
              '    if (arg0 != arg1) {}\n'
              '    if (arg0 != NULL) {}\n'
              '    if (arg0 == 0) {}\n'
              '    if (var_v0 == arg0) {}\n'
              '    if (anything != arg0) {}\n'
              '    if (arg2 != other) {}\n'
              '    if (y == arg2) {}\n'
              '    if (record.unknown != arg0) {}\n'
              '    if (M2C_FIELD(arg0, f32 *, 4) != arg1) {}\n'
              '    if (arg2 <= other) {}\n'
              '    if (words != &record_word) {}\n'
              '}\n')
    assert seeds.ido_pointer_comparisons(source, header) == source
