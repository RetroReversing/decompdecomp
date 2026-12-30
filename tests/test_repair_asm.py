"""Repair families read the target's assembly under the names the C uses."""
import re
import struct
from pathlib import Path
from types import SimpleNamespace

from decompnet import consoles
from decompnet.app import draft_repairs, library_registry, repair_asm, similar_matches
from decompnet.app.engine.judging import JudgeMixin
from decompnet.rom.symbols import Symbol, SymbolTable


def declared(module):
    """A repair as the app's lanes find it: the library's Rust registry too, which the package's own doesn't list."""
    return next(repair for repair in library_registry.everything() if repair.module == module)


class Net:
    def rename_tokens(self, proj, token):
        return {'func_8005BB50': 'sprintf', 'func_80001000': 'strcmp', 'D_8006DF60': 'sBusy'}.get(token, token)


ASM = '''jal        func_8005BB50
 jal        func_80001000
 lw         $v0, %lo(D_8006DF60)($v0)
 jal        func_80045398
'''


def test_names_the_source_uses():
    out = repair_asm.current(Net(), {}, {'asm': ASM}, 'void f(void) { sprintf(b); func_80001000(); sBusy = 0; func_80045398(); }')
    assert 'jal        sprintf' in out and '%lo(sBusy)' in out
    assert 'jal        func_80001000' in out and 'jal        func_80045398' in out  # the C's own spelling stays


def test_unchanged_without_names_or_a_reader():
    assert repair_asm.current(Net(), {}, {'asm': ASM}, 'void f(void) {}') == ASM
    assert repair_asm.current(object(), {}, {'asm': ASM}, 'sprintf') == ASM
    assert repair_asm.current(Net(), {}, {'asm': ''}, 'sprintf') == ''


def test_renames_are_only_the_renamed_names_and_apply_follows_the_source():
    names = repair_asm.renames(Net(), {}, ASM)
    assert names == {'func_8005BB50': 'sprintf', 'func_80001000': 'strcmp', 'D_8006DF60': 'sBusy'}
    assert 'jal        strcmp' in repair_asm.apply(ASM, names, 'strcmp(a, b);')
    assert repair_asm.apply(ASM, {}, 'strcmp') == ASM


class GbaNet:
    """A GBA project's console and symbols: `_call_via_r1` is the thunk at 0x08000148."""

    def console(self, proj):
        return consoles.get(proj['platform'])

    def symbols(self, project_id):
        return SimpleNamespace(name_at=lambda address: ('_call_via_r1', 0) if address == 0x08000148 else ('x', 1))


GBA = {'id': 1, 'platform': 'gba'}
# a call to a label luvdis made no function of, and a tested callback called through the thunk
STORED = ('f:\n\tpush {r4, lr}\n\tadds r4, r0, #0\n\tldr r2, _08000018 @ =0x03000000\n\tmovs r1, #0\n\tstr r1, [r2]\n\tbl _0801FFA4\n'
          '\tldr r1, [r4]\n\tcmp r1, #0\n\tbeq _08000014\n\tbl sub_08000148\n_08000014:\n\tpop {r0}\n\tbx r0\n'
          '_08000018: .4byte 0x03000000\n')


def test_a_source_drafted_with_the_respelled_calls_reads_them():
    source = 'void f(void) { *(s32 *) 0x03000000 = 0; sub_0801FFA4(); cb(); }'
    out = repair_asm.current(GbaNet(), GBA, {'asm': STORED}, source)
    assert 'bl sub_0801FFA4\n' in out and 'bl _call_via_r1\n' in out
    assert out == consoles.get('gba').draft_call_names(STORED, GbaNet().symbols(1).name_at)
    assert repair_asm.current(GbaNet(), {'id': 1, 'platform': 'n64'}, {'asm': STORED}, source) == STORED


def test_a_source_that_still_calls_a_stored_name_keeps_it():
    out = repair_asm.current(GbaNet(), GBA, {'asm': STORED}, 'void f(void) { _0801FFA4(); sub_08000148(); }')
    assert out == STORED
    # one call at a time: the thunk's old spelling stays while the bare label is taken up
    out = repair_asm.current(GbaNet(), GBA, {'asm': STORED}, 'void f(void) { sub_0801FFA4(); sub_08000148(); }')
    assert 'bl sub_0801FFA4\n' in out and 'bl sub_08000148\n' in out


def test_call_families_find_the_calls_under_the_sources_names():
    """The stored `bl _0801FFA4` gave arm_untouched_param_argument nothing for a draft that calls `sub_0801FFA4`, and
    the thunk's own name would take arm_call_veneer_indirect's children from a saved draft that calls `sub_X`."""
    def children(family, source):
        asm = repair_asm.current(GbaNet(), GBA, {'asm': STORED}, source)
        context = library_registry.draft_context(source, 'f', '', 'arm', asm, ())
        repair = declared(family)
        return repair.function()(**repair.arguments(context))

    new = 'void sub_0801FFA4(void);\n\nvoid f(void) {\n    *(s32 *) 0x03000000 = 0;\n    sub_0801FFA4();\n}\n'
    assert children('arm_untouched_param_argument', new)
    old = 'void f(void *arg0) {\n    if (M2C_FIELD(arg0, s32 *, 0) != 0) {\n        sub_08000148();\n    }\n}\n'
    assert children('arm_call_veneer_indirect', old)
    every_call = consoles.get('gba').draft_call_names(STORED, GbaNet().symbols(1).name_at)
    repair = declared('arm_call_veneer_indirect')
    assert not repair.function()(**repair.arguments(library_registry.draft_context(old, 'f', '', 'arm', every_call, ())))


def test_the_donor_profile_repairs_read_the_respelled_calls(monkeypatch):
    """One of the lanes that passed the stored assembly straight on."""
    seen = []
    monkeypatch.setattr(draft_repairs, 'variants', lambda source, name, arch, asm, *a, **k: seen.append(asm) or [])
    row = {'name': 'f', 'asm': STORED}
    similar_matches.donor_repairs(GbaNet(), GBA | {'arch': 'arm'}, row, 'void f(void) { sub_0801FFA4(); }', {}, '')
    assert 'bl sub_0801FFA4\n' in seen[0] and row['asm'] == STORED


def test_canonical_assembly_names_every_current_target_without_a_source():
    out = repair_asm.canonical(Net(), {}, {'asm': ASM})
    assert 'jal        sprintf' in out and 'jal        strcmp' in out and '%lo(sBusy)' in out
    assert 'jal        func_80045398' in out
    assert repair_asm.canonical(object(), {}, {'asm': ASM}) == ASM


def test_data_filed_as_a_neighbour_plus_an_offset_is_named_as_the_source_names_it():
    """The split spelled D_80022D24 as `D_80022B20 + 0x204`, so a rule guarded on `%lo(name)` never fired."""
    asm = 'lui $v0, %hi(D_80022B20 + 0x204)\n lbu $v0, %lo(D_80022B20 + 0x204)($v0)\n lw $a0, %lo(D_8006DF00 + 96)($a0)\n'
    out = repair_asm.current(Net(), {}, {'asm': asm}, 'extern u8 D_80022D24; void f(void) { sBusy = D_80022D24; }')
    assert '%hi(D_80022D24)' in out and '%lo(D_80022D24)($v0)' in out
    assert '%lo(sBusy)($a0)' in out  # a renamed one, by its new name
    assert repair_asm.current(Net(), {}, {'asm': asm}, 'void f(void) {}') == asm


class RenamedNet(GbaNet):
    """The engine's own renaming over a project's symbols, whose functions were named since the split."""

    def __init__(self, symbols):
        self.table = SymbolTable([Symbol(name, address, 32, kind) for name, address, kind in symbols])

    def symbols(self, project_id):
        return self.table

    def rename_tokens(self, proj, text):
        return JudgeMixin.rename_tokens(self, proj, text)


RENAMED = RenamedNet([('Task_Init', 0x0800ABCC, 'func'), ('Task_Run', 0x0801FFA4, 'func'), ('sPalette', 0x0800C000, 'data'),
                      ('_call_via_r1', 0x08000148, 'func')])
CALLS = ('f:\n\tpush {lr}\n\tbl sub_0800ABCC\n\tbl _0801FFA4\n\tbl sub_08000148\n\tbl sub_0800ABDC\n\tpop {r0}\n\tbx r0\n'
         '_08000018: .4byte sub_0800ABCD\n_0800001C: .4byte sub_0800C000\n\tbl sub_0800ABCC_2\n\tbl nullsub_0800ABCC\n')


def test_a_gba_functions_new_name_is_read_where_the_split_wrote_its_address():
    out = repair_asm.current(RENAMED, GBA, {'asm': CALLS}, 'void f(void) { Task_Init(); Task_Run(); g(Task_Init); }')
    assert out == (CALLS.replace('bl sub_0800ABCC\n', 'bl Task_Init\n').replace('sub_0800ABCD', 'Task_Init')  # (odd: Thumb)
                   .replace('_0801FFA4', 'Task_Run')  # a bare label the console respells, then renamed
                   .replace('sub_08000148', '_call_via_r1'))
    # the inside of a function, data and names that only hold another's stay; so does what the source still calls
    old = repair_asm.current(RENAMED, GBA, {'asm': CALLS}, 'void f(void) { sub_0800ABCC(); Task_Init(); sub_08000148(); }')
    assert 'bl sub_0800ABCC\n' in old and 'bl sub_08000148\n' in old
    assert 'bl sub_0800ABCC\n' in repair_asm.current(RENAMED, GBA, {'asm': CALLS}, 'void f(void) {}')
    assert 'bl Task_Init\n' in repair_asm.canonical(RENAMED, GBA, {'asm': CALLS})


def test_the_new_name_gives_a_call_family_its_children():
    source = 'void Task_Init(void);\n\nvoid f(void) {\n    *(s32 *) 0x03000000 = 0;\n    Task_Init();\n}\n'
    stored = STORED.replace('_0801FFA4', 'sub_0800ABCC')
    repair = declared('arm_untouched_param_argument')

    def children(asm):
        return repair.function()(**repair.arguments(library_registry.draft_context(source, 'f', '', 'arm', asm, ())))
    assert not children(stored)
    assert children(repair_asm.current(RENAMED, GBA, {'asm': stored}, source))


def test_the_engine_renames_what_each_consoles_split_names():
    assert RENAMED.rename_tokens(GBA, 'bl sub_0800ABCC\n.4byte sub_0800ABCD\nbl sub_0800ABDC sub_0800C000 xsub_0800ABCC') \
        == 'bl Task_Init\n.4byte Task_Init\nbl sub_0800ABDC sub_0800C000 xsub_0800ABCC'
    assert RENAMED.rename_tokens(GBA, 'bl sub_08000148') == 'bl sub_08000148'  # thunk_calls decides how that one reads
    # an N64 game's are func_, as ever, and a `sub_` there is somebody's own name
    n64 = {'id': 1, 'platform': 'n64'}
    net = RenamedNet([('sprintf', 0x8005BB50, 'func'), ('sBusy', 0x8006DF60, 'data')])
    text = 'jal func_8005BB50\njal sub_8005BB50\njal func_8005BB51\nlw $v0, %lo(D_8006DF60)($v0)\nlw $v0, %lo(D_8005BB54)($v0)'
    assert net.rename_tokens(n64, text) == ('jal sprintf\njal sub_8005BB50\njal func_8005BB51\nlw $v0, %lo(sBusy)($v0)\n'
                                            # (a function holds no data: overlays share addresses, and this is another one's)
                                            'lw $v0, %lo(D_8005BB54)($v0)')
    assert repair_asm.current(net, n64, {'asm': text}, 'sprintf(b); sBusy = 1;') \
        == text.replace('func_8005BB50', 'sprintf').replace('D_8006DF60', 'sBusy')
    assert consoles.get('gba').split_address('sub_0800ABCD') == 0x0800ABCC
    for console in consoles.CONSOLES:
        assert console.id == 'gba' or console.split_functions == ('func_',)


def test_a_call_only_the_respelled_listing_has_does_not_shift_the_others():
    """A switch's arms read as code add calls: paired by position, every later call took its neighbour's name."""
    asm = 'bl sub_0800ABCC\nbl sub_0801FFA4\nbl sub_08000148\n'
    more = 'bl sub_08004444\nbl sub_0800ABCC\nbl sub_0801FFA4\nbl _call_via_r1\n'
    console = SimpleNamespace(draft_call_names=lambda text, name_at: more, split_address=consoles.get('gba').split_address)
    net = SimpleNamespace(console=lambda proj: console, symbols=lambda project_id: None)
    assert repair_asm.renames(net, GBA, asm) == {'call sub_08000148': '_call_via_r1'}
    more = 'bl sub_0800ABCC\nbl sub_0801FFA4\nbl sub_08004444\nbl _call_via_r1\n'  # which of the two it is, nobody can tell
    assert repair_asm.renames(net, GBA, asm) == {}


# a switch as luvdis leaves it: the table's address is in the pool at the function's end, and its arms are `.byte` rows
SWITCH = (struct.pack('<8H', 0xB500, 0x2801, 0xD809, 0x0080, 0x4906, 0x1840, 0x6800, 0x4687)
          + struct.pack('<2I', 0x08000118, 0x08000120)
          + struct.pack('<4H', 0x2005, 0x3001, 0xBD00, 0)  # movs r0, #5; adds r0, #1; pop {pc}
          + struct.pack('<2H', 0x2007, 0xE7FA)  # movs r0, #7; b _0800011A
          + struct.pack('<I', 0x08000110))
SWITCH_ROW = {'name': 'sub_08000100', 'vram': 0x08000100, 'target': SWITCH, 'meta': '{}', 'asm': '''\tthumb_func_start sub_08000100
sub_08000100:
\tpush {lr}
\tcmp r0, #0x01
\tbhi _0800011A
\tlsls r0, r0, #0x02
\tldr r1, _08000124 @ =0x08000110
\tadds r0, r0, r1
\tldr r0, [r0, #0x00]
\tmov pc, r0
''' + '\t.byte ' + ', '.join(f'0x{b:02X}' for b in SWITCH[16:]) + '\n'}


def test_the_families_read_a_switchs_arms_as_the_draft_does():
    """The draft had the whole switch while the families were given its arms as `.byte` rows."""
    stored = SWITCH_ROW['asm']
    out = repair_asm.current(GbaNet(), GBA, SWITCH_ROW, 'int sub_08000100(int a) { switch (a) { } }')
    assert '_08000120:\n\tmovs r0, #7\n' in out and '.4byte _08000120\n' in out and out.count('.byte') == 1, out  # (the zeros that align)
    assert out == consoles.get('gba').draft_call_names(stored, GbaNet().symbols(1).name_at, SWITCH_ROW)
    assert repair_asm.canonical(GbaNet(), GBA, SWITCH_ROW) == repair_asm.listing(GbaNet(), GBA, SWITCH_ROW) == out
    assert repair_asm.listing(GbaNet(), GBA, SWITCH_ROW | {'asm': out}) == out  # given again, it stays
    assert SWITCH_ROW['asm'] == stored
    # without its bytes, and on a console that adds nothing, the stored one
    assert repair_asm.listing(GbaNet(), GBA, {'asm': stored}) == stored
    assert repair_asm.listing(GbaNet(), {'id': 1, 'platform': 'n64'}, SWITCH_ROW) == stored


def test_the_judge_worker_sends_the_listing_the_families_read(monkeypatch):
    """The match-function skill's prove_chain.py reads this one."""
    from decompnet import hosted_judge
    from decompnet.app import (
        capture_followup_repairs,
        float_literal_words,
        local_array_initializers,
        promoted_entry_repairs,
        rodata_literal,
        switch_tables,
        symbol_neighbours,
    )

    class JudgeNet(GbaNet):
        def cfg(self, proj):
            return {'compiler': {'toolchain': 'gcc-3.0-gba', 'flags': ['-Os']}}

        def _context(self, project_id, unit):
            return {'header': ''}

    row = SWITCH_ROW | {'unit': '', 'best_source': ''}
    monkeypatch.setattr(hosted_judge, 'lookup', lambda net, request: (GBA | {'arch': 'arm', 'big_endian': 0}, row))
    for module in (float_literal_words, local_array_initializers, rodata_literal, switch_tables, symbol_neighbours):
        monkeypatch.setattr(module, 'read', lambda *args: {})
    monkeypatch.setattr(capture_followup_repairs, 'callee_evidence', lambda *args: '')
    monkeypatch.setattr(promoted_entry_repairs, 'scope', lambda *args: None)
    info = hosted_judge.function_info(JudgeNet(), {})
    assert info['asm'] == repair_asm.listing(GbaNet(), GBA, row) and 'movs r0, #7' in info['asm']


def test_no_lane_gives_the_library_the_stored_text():
    """`current` and `canonical` take the function's row: given only its text they can't read a switch's arms."""
    root = Path(repair_asm.__file__).parent
    for path in root.rglob('*.py'):
        for call in re.findall(r"repair_asm\.(?:current|canonical)\(.*", path.read_text()):
            assert "['asm'] or ''" not in call and ".get('asm')" not in call, f'{path.name}: {call[:120]}'


def test_a_split_label_inside_a_symbol_is_read_as_the_symbol_and_an_offset():
    """The split names data inside another symbol by its own address (`%lo(D_80238618)`) and the C writes
    `&frame + 0x8C`: a guard on `%lo(frame + 0x8C)` found nothing."""
    net = SimpleNamespace(rename_tokens=lambda proj, token: {'D_80238618': 'frame+0x8C'}.get(token, token))
    asm = 'lui        $a0, %hi(D_80238618)\n lw         $a0, %lo(D_80238618)($a0)\n'
    out = repair_asm.current(net, {}, {'asm': asm}, 'x = M2C_FIELD(&frame, s32 *, 0x8C);')
    assert out == 'lui        $a0, %hi(frame + 0x8C)\n lw         $a0, %lo(frame + 0x8C)($a0)\n'
    # a source that spells the label, or neither, keeps the listing as it is
    assert repair_asm.current(net, {}, {'asm': asm}, 'x = D_80238618; y = &frame;') == asm
    assert repair_asm.current(net, {}, {'asm': asm}, 'frame(x);') == asm


def test_data_inside_another_overlay_s_function_keeps_its_own_name():
    """Two globals 0x24 apart read as offsets from one function made the draft compute the second from the first."""
    table = SymbolTable([Symbol('updatePath', 0x80168468, 0x1F0, 'func'), Symbol('gRecords', 0x80170000, 0x40, 'data')])
    assert table.name_at(0x8016858C) == ('updatePath', 0x124)  # (what contains an address, for code)
    assert table.data_at(0x8016858C) == ('D_8016858C', 0) and table.data_label(0x801685B0) == 'D_801685B0'
    assert table.data_at(0x80168468) == ('updatePath', 0)  # (its own address: a callback)
    assert table.data_label(0x80170024) == 'gRecords+0x24'
    assert table.resolve('D_801685B0') == 0x801685B0
