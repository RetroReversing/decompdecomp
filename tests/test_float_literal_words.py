"""float_literal_words: the words of a function's float constants, read from the game for float_literal_global.

m2c names a float constant from the compiler's literal pool by its address (`extern f32 D_8000930C;`); the library's
float_literal_global writes the literal (`500.0f`) when the app hands it the word. Three N64 functions built by SN GCC
2.8.1 went 10 -> 0 that way from their drafts (docs/learnings/finding/float-literal-through-global.md)."""
import struct

import pytest

from decompnet.app import draft_repairs, float_literal_words, library_registry, repair_asm
from decompnet.network import AmbiguousRead
from decomprepair import registry
from decomprepair.symbols import Symbol, SymbolTable

pytest.importorskip('decomprepair.float_literal_global')

SOURCE = '''extern f32 D_8000930C;
extern f32 D_801700D0;
s32 check(void *);

void f(void *arg0) {
    f32 temp_fs0;

    temp_fs0 = D_801700D0;
    if ((temp_fs0 < D_8000930C) && (check(arg0) != 0)) {
        *(s32 *)((s8 *)arg0 + 0x64) = 0x64;
    }
}
'''
ASM = '''glabel f
/* 0 80077E80 3C028017 */  lui        $v0, %hi(D_801700D0)
/* 4 80077E84 C45400D0 */  lwc1       $fs0, %lo(D_801700D0)($v0)
/* 8 80077E88 3C018001 */  lui        $at, %hi(D_8000930C)
/* C 80077E8C C420930C */  lwc1       $fv0, %lo(D_8000930C)($at)
/* 10 80077E90 4600A03C */  c.lt.s     $fs0, $fv0
'''
VRAM = 0x80077E80


class Net:
    """The engine's read-only facts the reader asks for: symbols, cross-references, the ROM reader."""

    def __init__(self, memory, used_by, kind='rom', big_endian=True):
        self.memory, self.used_by, self.kind, self.big_endian = memory, used_by, kind, big_endian
        self.reads = 0

    def is_rom(self, proj):
        return self.kind == 'rom'

    def cfg(self, proj):
        return {'kind': self.kind, 'big_endian': self.big_endian}

    def symbols(self, project_id):
        return SymbolTable([Symbol('D_8000930C', 0x8000930C, 4, 'data'), Symbol('D_801700D0', 0x801700D0, 4, 'data')])

    def xrefs(self, proj):
        return {'used_by': self.used_by}

    def reader(self, proj, fn):
        def read(address, size):
            self.reads += 1
            return self.memory.get(address)
        return read


PROJ = {'id': 1, 'arch': 'mips'}
FN = {'name': 'f', 'vram': VRAM, 'asm': ASM}


def _net(word=0x43FA0000, users=(VRAM,), **kw):
    memory = {0x8000930C: struct.pack('>I', word), 0x801700D0: struct.pack('>I', 0x42C80000)}
    if not kw.get('big_endian', True):
        memory = {address: data[::-1] for address, data in memory.items()}
    return Net(memory, {0x8000930C: set(users), 0x801700D0: {VRAM, 0x80001000}}, **kw)


def test_a_constant_loaded_through_at_and_used_by_one_function_gives_its_word():
    net = _net()
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x43FA0000}
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x43FA0000} and net.reads == 1  # kept


def test_a_renamed_constant_has_its_word_under_the_name_the_draft_reads():
    net = _net()
    net.rename_tokens = lambda proj, token: {'D_8000930C': 'sLimit'}.get(token, token)
    words = float_literal_words.read(net, PROJ, FN)
    assert words == {'D_8000930C': 0x43FA0000, 'sLimit': 0x43FA0000}
    source = SOURCE.replace('D_8000930C', 'sLimit')
    asm = repair_asm.current(net, PROJ, {'asm': ASM}, source)
    children = registry.run('float_literal_global', source=source, name='f', header='', asm=asm, words=words)
    assert any('temp_fs0 < 500.0f' in child for _, child in children)


def test_little_endian_games_are_read_in_their_byte_order():
    assert float_literal_words.read(_net(big_endian=False), PROJ, FN) == {'D_8000930C': 0x43FA0000}


def test_nothing_for_a_shared_word_an_implausible_word_or_another_kind_of_project():
    assert float_literal_words.read(_net(users=(VRAM, 0x80001000)), PROJ, FN) == {}  # a variable another function uses
    for word in (0x80123456, 0x00000064, 0, 0x7FC00000):  # a pointer, a small integer, zero, NaN
        assert float_literal_words.read(_net(word), PROJ, FN) == {}, hex(word)
    assert float_literal_words.read(_net(kind='fork'), PROJ, FN) == {}
    assert float_literal_words.read(_net(), {'id': 1, 'arch': 'ppc'}, FN) == {}
    assert float_literal_words.read(_net(), PROJ, dict(FN, asm=ASM.replace('($at)', '($v1)'))) == {}
    gp = ASM.replace('%lo(D_8000930C)($at)', '%gp_rel(D_8000930C)($gp)')
    assert float_literal_words.read(_net(), PROJ, dict(FN, asm=gp)) == {'D_8000930C': 0x43FA0000}


def test_a_constant_no_segment_lists_is_read_from_the_image_loaded_with_the_code():
    net = _net()
    constants, net.memory = net.memory, {}
    assert float_literal_words.read(net, PROJ, FN) == {}
    net = _net()
    net.memory = {}
    unlisted = net.reader(PROJ, FN)
    unlisted.own_image = lambda address, size: constants.get(address)
    net.reader = lambda proj, fn: unlisted
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x43FA0000}
    # still nothing when that image doesn't hold it (code loaded at another offset)
    net.__dict__.pop('_float_literal_words')
    unlisted.own_image = lambda address, size: None
    assert float_literal_words.read(net, PROJ, FN) == {}


def test_a_reader_that_fails_gives_no_words():
    net = _net()
    net.xrefs = lambda proj: (_ for _ in ()).throw(OSError('no ROM'))
    assert float_literal_words.read(net, PROJ, FN) == {}


def test_the_draft_pass_hands_the_words_to_the_library_and_proposes_the_literal():
    words = float_literal_words.read(_net(), PROJ, FN)
    labels = {}
    out = draft_repairs.variants(SOURCE, 'f', 'mips', ASM, labels=labels, limit=None, words=words)
    children = [text for text in out if labels.get(text) == 'float_literal_global']
    assert children and all('temp_fs0 < 500.0f' in text for text in children)
    labels = {}
    out = draft_repairs.variants(SOURCE, 'f', 'mips', ASM, labels=labels, limit=None)
    assert not [text for text in out if labels.get(text) == 'float_literal_global']  # no words, no proposal


def test_the_local_lane_carries_the_words():
    context = library_registry.draft_context(SOURCE, 'f', '', 'mips', ASM, (), {'D_8000930C': 0x43FA0000})
    [call] = [call for call in library_registry.local_calls(context) if call[1] == ('float_literal_global',)]
    name, args, kwargs = call
    assert kwargs['words'] == {'D_8000930C': 0x43FA0000}
    assert '500.0f' in registry.run(*args, **kwargs)[0][1]
    assert library_registry.draft_context(SOURCE, 'f', '', 'mips', ASM, ())['words'] == {}



DOUBLE_ASM = '''glabel f
/* 0 80077E80 3C018010 */  lui        $at, %hi(D_800D2EF0)
/* 4 80077E84 D42A2EF0 */  ldc1       $ft3, %lo(D_800D2EF0)($at)
/* 8 80077E88 3C018001 */  lui        $at, %hi(D_8000930C)
/* C 80077E8C C420930C */  lwc1       $fv0, %lo(D_8000930C)($at)
'''


class DoubleNet(Net):
    def symbols(self, project_id):
        return SymbolTable([Symbol('D_800D2EF0', 0x800D2EF0, 8, 'data'), Symbol('D_8000930C', 0x8000930C, 4, 'data')])


def _double_net(value=0x3FE0000000000000, **kw):
    memory = {0x800D2EF0: struct.pack('>Q', value), 0x8000930C: struct.pack('>I', 0x43FA0000)}
    return DoubleNet(memory, {0x800D2EF0: {VRAM}, 0x8000930C: {VRAM}}, **kw)


def test_a_double_loaded_through_at_gives_its_eight_bytes_and_a_float_its_four():
    pytest.importorskip('decomprepair.double_literal_global')
    words = float_literal_words.read(_double_net(), PROJ, dict(FN, asm=DOUBLE_ASM))
    assert words == {'D_800D2EF0': 0x3FE0000000000000, 'D_8000930C': 0x43FA0000}
    assert float_literal_words.loads(DOUBLE_ASM) == {'D_800D2EF0': 8, 'D_8000930C': 4}


def test_a_double_that_is_zero_a_denormal_or_loaded_at_both_widths_is_not_a_constant():
    pytest.importorskip('decomprepair.double_literal_global')
    for value in (0, 0x80123456, 0x7FF0000000000000):
        assert 'D_800D2EF0' not in float_literal_words.read(_double_net(value), PROJ, dict(FN, asm=DOUBLE_ASM)), hex(value)
    both = DOUBLE_ASM + '/* 10 80077E90 D42A2EF0 */  lwc1       $fv1, %lo(D_800D2EF0)($at)\n'
    assert float_literal_words.loads(both) == {'D_8000930C': 4}


def test_the_draft_pass_proposes_the_double_literal():
    pytest.importorskip('decomprepair.double_literal_global')
    source = '''extern f64 D_800D2EF0;

void f(f32 *out, s32 arg1) {
    f32 temp_fv0;

    temp_fv0 = (f32) ((f64) (f32) arg1 + D_800D2EF0);
    out[0] = temp_fv0;
}
'''
    words = float_literal_words.read(_double_net(), PROJ, dict(FN, asm=DOUBLE_ASM))
    labels = {}
    out = draft_repairs.variants(source, 'f', 'mips', DOUBLE_ASM, labels=labels, limit=None, words=words)
    children = [text for text in out if labels.get(text) == 'double_literal_global']
    assert children and all('(f32) arg1 + 0.5)' in text for text in children)


def test_a_double_gas_loads_into_a_register_pair_is_eight_bytes():
    # A 1133-instruction effect spawner (KMC GCC 2.7.2) keeps a sine loop's phase offset in $s4/$s5 across the loop's
    # calls: GAS's `li.d` loads it with one `lui $at` and two `lw`. A global read into a pair uses its own destination
    # registers, and a jump table or indexed read has an `addu $at` between the `lui` and the `lw`.
    pair = '''glabel f
/* 0 80071DEC 3C01800D */  lui        $at, %hi(D_800D47F8)
/* 4 80071DF0 8C3447F8 */  lw         $s4, %lo(D_800D47F8)($at)
/* 8 80071DF4 8C3547FC */  lw         $s5, %lo(D_800D47FC)($at)
/* C 80071DF8 3C01800D */  lui        $at, %hi(D_800D4800)
/* 10 80071DFC D43E4800 */  ldc1       $fs5, %lo(D_800D4800)($at)
/* 14 80071E00 3C01800D */  lui        $at, %hi(jtbl_800D47E0)
/* 18 80071E04 00220821 */  addu       $at, $at, $v0
/* 1C 80071E08 8C2247E0 */  lw         $v0, %lo(jtbl_800D47E0)($at)
/* 20 80071E0C 3C02800D */  lui        $v0, %hi(D_800D4818)
/* 24 80071E10 8C424818 */  lw         $v0, %lo(D_800D4818)($v0)
'''
    assert float_literal_words.loads(pair) == {'D_800D47F8': 8, 'D_800D4800': 8}


def test_a_constant_with_no_symbol_is_read_at_the_address_its_name_says():
    """An N64 game's .rodata the import never listed had no symbols for its constants: the draft named them
    D_800042C0, and with no symbol of that name the words were empty, so no literal was ever proposed."""
    net = _net()
    net.symbols = lambda project_id: SymbolTable([])
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x43FA0000}


def test_a_second_function_at_the_same_address_still_makes_a_word_shared():
    net = _net()
    net.xrefs = lambda proj: {'used_by': net.used_by, 'used_by_ids': {0x8000930C: {1, 2}}}
    assert float_literal_words.read(net, PROJ, dict(FN, id=1)) == {}
    assert net.reads == 0


def test_every_pool_constant_of_a_large_function_is_a_candidate():
    """A 3,047-instruction SN GCC 2.8.1 renderer loads 109 pool floats and doubles; sixteen were offered, all of them
    together took it from 83374 to 69338 (-mfp32)."""
    asm = 'glabel f\n' + ''.join(f'/* 0 0 0 */  lui $at, %hi(D_8000{0x1880 + 4 * i:04X})\n'
                                 f'/* 0 0 0 */  lwc1 $fv0, %lo(D_8000{0x1880 + 4 * i:04X})($at)\n' for i in range(40))
    assert len(float_literal_words.loads(asm)) == 40


RAW_ASM = '''glabel f
/* 0 80269000 3C010021 */  lui        $at, 0x21
/* 4 80269004 C420E3D4 */  lwc1       $fv0, -0x1C2C($at)
/* 8 80269008 3C010021 */  lui        $at, 0x21
/* C 8026900C AC22E3D8 */  sw         $v0, -0x1C28($at)
/* 10 80269010 3C010021 */  lui        $at, 0x21
/* 14 80269014 C420E3DC */  lwc1       $fv0, -0x1C24($at)
'''


def test_raw_pool_loads_of_an_overlay_without_kseg0_name_their_word_by_address():
    """#overlay: `lui $at, 0x21` / `lwc1 -0x1C2C($at)` has no symbol; the library's raw_float_loads reads
    `D_0020E3D4` as that pair's address, so the reader supplies the word under that name (a stored word is not one)."""
    assert float_literal_words.loads(RAW_ASM) == {'D_0020E3D4': 4, 'D_0020E3DC': 4}
    memory = {0x20E3D4: struct.pack('>I', 0x3D4CCCCD), 0x20E3DC: struct.pack('>I', 0x40000000)}
    net = Net(memory, {})
    net.symbols = lambda project_id: SymbolTable([])
    fn = {'name': 'f', 'vram': 0x80269000, 'asm': RAW_ASM}
    assert float_literal_words.read(net, PROJ, fn) == {'D_0020E3D4': 0x3D4CCCCD, 'D_0020E3DC': 0x40000000}


def test_a_raw_pool_zero_is_handed_over_only_beside_a_constant_of_the_same_pool():
    """A zero word may be a variable, so 0.0 counts only where the pool plainly holds constants; a named symbol's zero
    never does (test_a_double_that_is_zero_...)."""
    fn = {'name': 'f', 'vram': 0x80269000, 'asm': RAW_ASM}
    def read(first, second):
        net = Net({0x20E3D4: struct.pack('>I', first), 0x20E3DC: struct.pack('>I', second)}, {})
        net.symbols = lambda project_id: SymbolTable([])
        return float_literal_words.read(net, PROJ, fn)
    assert read(0, 0x40000000) == {'D_0020E3D4': 0, 'D_0020E3DC': 0x40000000}
    assert read(0, 0) == {}


def test_two_lwc1_through_at_are_one_eight_byte_load():
    asm = ('lui $at, %hi(D_80092328)\nlwc1 $f19, %lo(D_80092328)($at)\nlwc1 $f18, %lo(D_80092328 + 0x4)($at)\n'
           'lui $at, %hi(D_80092000)\nlwc1 $f4, %lo(D_80092000)($at)\n')
    assert float_literal_words.loads(asm) == {'D_80092328': 8, 'D_80092000': 4}


def test_a_double_s_two_lwc1_may_be_apart_and_name_the_second_word():
    asm = ('lui $at, %hi(D_800DDFB0)\nlwc1 $ft5f, %lo(D_800DDFB0)($at)\nnop\nlwc1 $ft5, %lo(D_800DDFB0 + 0x4)($at)\n'
           'lui $at, %hi(D_800DDFBC)\nlwc1 $ft2, %lo(D_800DDFBC)($at)\nnop\nlwc1 $ft2f, %lo(D_800DDFB8)($at)\n')
    assert float_literal_words.loads(asm) == {'D_800DDFB0': 8, 'D_800DDFB8': 8}
    # Two floats side by side each have a `lui` of their own.
    floats = ('lui $at, %hi(D_800DDFB8)\nlwc1 $f0, %lo(D_800DDFB8)($at)\n'
              'lui $at, %hi(D_800DDFBC)\nlwc1 $f2, %lo(D_800DDFBC)($at)\n')
    assert float_literal_words.loads(floats) == {'D_800DDFB8': 4, 'D_800DDFBC': 4}


def test_a_constant_in_an_overlays_unmapped_pool_is_read_at_the_codes_own_offset():
    """No segment holds an overlay's pool past its code: the reader answers None and the judge reads it beside the code
    (`own_image`). The draft must read the same place, or a constant the judge names stays an address."""
    net = _net()
    net.memory = {}

    def reader(proj, fn):
        def read(address, size):
            return None
        read.own_image = lambda address, size: struct.pack('>I', 0x43FA0000) if address == 0x8000930C else None
        return read
    net.reader = reader
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x43FA0000}


def test_a_pool_address_written_in_halves_is_read_as_its_numbers():
    """spimdisasm's spelling for a module linked without its KSEG0 bit: 721 functions of one game had no float read."""
    from decompnet.app import float_literal_words, repair_asm
    from decompnet.rom.split import pool_loads_as_numbers
    asm = '\n'.join([
        'glabel f',
        '/* 10 80100010 3C010010 */  lui        $at, (0x1005E0 >> 16)',
        '/* 14 80100014 C42005E0 */  lwc1       $fv0, (0x1005E0 & 0xFFFF)($at)',
        '/* 18 80100018 3C010021 */  lui        $at, (0x210000 >> 16)',
        '/* 1C 8010001C D420B290 */  ldc1       $fv1, -0x4D70($at)',
        '/* 20 80100020 3C013F80 */  lui        $at, (0x3F800000 >> 16)',
        '/* 24 80100024 44810000 */  mtc1       $at, $f0',
        '/* 28 80100028 3C010010 */  lui        $at, (0x102100 >> 16)',
        '/* 2C 8010002C 8C222100 */  lw         $v0, (0x102100 & 0xFFFF)($at)',
        'endlabel f'])
    text = pool_loads_as_numbers(asm)
    assert 'lui        $at, 0x10\n' in text and 'lwc1       $fv0, 0x5E0($at)' in text and 'lui        $at, 0x21\n' in text
    assert '(0x3F800000 >> 16)' in text and '(0x102100 & 0xFFFF)($at)' in text  # neither is a float's address
    assert float_literal_words.loads(asm) == {'D_001005E0': 4, 'D_0020B290': 8}
    assert repair_asm.apply(asm, {}, 'void f(void) {}') == text  # what the library is given


def test_a_symbol_the_function_changes_or_indexes_is_no_constant():
    """A racing game's globals read as literals: the function that adds to a position every frame also loads it through $at."""
    def words(more):
        return float_literal_words.read(_net(), PROJ, dict(FN, asm=ASM + more))
    assert words('/* 14 80077E94 */  swc1       $fv0, %lo(D_801700D4)($at)\n') == {'D_8000930C': 0x43FA0000}
    assert words('/* 14 80077E94 */  addiu      $v0, $v0, %lo(D_8000930C + 0x4)\n') == {'D_8000930C': 0x43FA0000}  # (its neighbour)
    assert words('/* 14 80077E94 */  swc1       $fv0, %lo(D_8000930C)($at)\n') == {}
    assert words('/* 14 80077E94 */  addiu      $v0, $v0, %lo(D_8000930C)\n') == {}
    assert words('/* 14 */  lui        $at, %hi(D_8000930C)\n/* 18 */  addu       $at, $at, $t3\n'
                 '/* 1C */  lwc1       $ft2, %lo(D_8000930C)($at)\n') == {}


def _unmapped(words, kind='data'):
    """A net whose split maps none of `words` ({address: word}): only the bytes loaded with the code hold them."""
    asm = ''.join(f'/* 0 */  lui        $at, %hi(D_{a:08X})\n/* 4 */  lwc1       $f0, %lo(D_{a:08X})($at)\n' for a in words)
    net = _net()
    net.memory, net.used_by = {}, {}
    net.symbols = lambda project_id: SymbolTable([Symbol(f'D_{a:08X}', a, 4, kind) for a in words])
    reader = net.reader(PROJ, FN)
    reader.own_image = lambda address, size: struct.pack('>I', words[address])
    net.reader = lambda proj, fn: reader
    return float_literal_words.read(net, PROJ, dict(FN, asm=asm))


def test_bytes_no_segment_maps_are_a_constant_only_when_somebody_would_write_it():
    assert _unmapped({0x8016D208: 0xC1E6028D}) == {}  # -28.75124: another file's bytes where the image ends
    for word in (0x43FA0000, 0x3E99999A, 0x4F000000, 0x3DAAAAAB, 0x3C8EFA35):  # 500, 0.3, 2^31, 1/12, pi/180
        assert _unmapped({0x8000930C: word}) == {'D_8000930C': word}, hex(word)
    # an odd value is a constant beside a plain one, not far from it
    assert set(_unmapped({0x8000930C: 0x43FA0000, 0x80009310: 0xC1E6028D})) == {'D_8000930C', 'D_80009310'}
    assert set(_unmapped({0x8000930C: 0x43FA0000, 0x8016D208: 0xC1E6028D})) == {'D_8000930C'}
    assert _unmapped({0x8000930C: 0x43FA0000}, kind='bss') == {}


def test_an_address_the_banks_disagree_about_is_read_with_the_codes_own_image():
    """gt64 func_801BDCC8, 0.9f: the captured runtime banks disagreed at its pool word, so no literal was offered."""
    net = _net(word=0x3F666666)

    def reader(proj, fn):
        def read(address, size):
            raise AmbiguousRead('captured runtime banks do not agree')
        read.own_image = lambda address, size: net.memory.get(address)
        return read

    net.reader = reader
    assert float_literal_words.read(net, PROJ, FN) == {'D_8000930C': 0x3F666666}


def test_pool_reads_by_address_are_written_as_literals():
    """An overlay linked without its KSEG0 bit: m2c reads its pool as `*(f64 *) 0x13B108`."""
    from decompnet.app.float_literal_words import at_addresses
    words = {'D_0013B108': 0x4000000000000000, 'D_0013B110': 0x3F800000}
    source = 'if (*(f64 *) 0x13B108 < v) { *(f32 *)0x13B110 = *(f32 *)0x13B110 + *(f32 *) 0x13B114; }'
    out = at_addresses(source, words)
    assert out == 'if (2.0 < v) { *(f32 *)0x13B110 = 1.0f + *(f32 *) 0x13B114; }'  # (a store and an unread word stay)
    assert at_addresses('x = *(f32 *) 0x13B108;', words) == 'x = *(f32 *) 0x13B108;'  # (the word is a double's)


def test_a_search_offers_each_child_with_the_literals_too():
    from decompnet.app import draft_repairs
    words = {'D_0013B108': 0x3F800000}
    source, child = 'a = *(f32 *) 0x13B108;', 'b = *(f32 *) 0x13B108;'
    labels = {child: 'some_family'}
    out = draft_repairs._with_address_literals(source, [child], words, labels, None)
    assert out == ['a = 1.0f;', child, 'b = 1.0f;']
    assert labels['a = 1.0f;'] == 'address_literal' and labels['b = 1.0f;'] == 'some_family'
    assert draft_repairs._with_address_literals(source, [child], words, {}, 2) == ['a = 1.0f;', child]
    assert draft_repairs._with_address_literals('a = 1;', [child], words, {}, None) == [child]
