"""What a function's extent holds, from its own flow (app/extent_entries.py): the splits certain enough to make, and what
the evidence and the brief say of the rest. All code here is invented."""
import struct

import pytest

from decompnet.app import boundary_evidence, boundary_repairs, extent_entries
from tests.test_entry_fix_apply import A0, BASE, JR_RA, NOP, RA, SP, V0, addiu, body, calling, j, jal, lw, project, sw

LEAF = [0x3C028001, addiu(V0, V0, 0x40), sw(V0, A0, 0), JR_RA, sw(0, A0, 4)]  # lui/addiu; sw; jr $ra; sw
STUB = [JR_RA, 0x00001021]  # return 0
RETURNS = [sw(A0, A0, 8), JR_RA, NOP]


def kinds(words, **kw):
    code = struct.pack('>%dI' % len(words), *words)
    return [(p.start, p.end, p.kind) for p in extent_entries.pieces(code, BASE, **kw)]


def endless():
    """A thread body: it opens a frame, then loops for ever; no return at all."""
    return [addiu(SP, SP, -0x18), sw(RA, SP, 0x10), jal(0x80023D58), NOP, j(BASE + 8), NOP]


def test_one_function_has_no_pieces():
    assert kinds(body()) == []
    assert kinds(endless() + [lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)]) == [], 'the dead epilogue is its own'


def test_every_shape_after_the_body_is_told_apart():
    late = [lw(5, A0, 4), *body()]
    first = body()
    words = first + STUB + body(0x20) + late + LEAF + [NOP, NOP] + [JR_RA, NOP]
    assert [k for _, _, k in kinds(words)] == ['body', 'stub', 'function', 'late', 'leaf', 'zeros', 'empty']


def test_a_function_after_a_loop_that_never_returns():
    assert kinds(endless() + body()) == [(0, 6, 'body'), (6, 13, 'function')]


def test_padding_and_data_after_a_dead_epilogue():
    words = endless() + [lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)] + [NOP, NOP, 0x80, 0xFFFFFFFF]
    assert kinds(words) == [(0, 6, 'body'), (6, 9, 'epilogue'), (9, 11, 'zeros'), (11, 13, 'leftover')]


def test_code_a_branch_reaches_is_the_functions_own():
    # beqz over a return to a second return: nothing after the first `jr $ra` is another function
    assert kinds([0x10800003, NOP, JR_RA, NOP, *RETURNS]) == []


def test_a_tail_jump_out_of_the_extent_says_nothing():
    """Where it goes isn't known, so neither is what the words after it are."""
    assert kinds([sw(A0, A0, 0), 0x03200008, NOP, *body()]) == []  # jr $t9


def switch(at_table):
    """A leaf with a two-case switch whose table address is built well before its load, as compilers hoist it."""
    high, low = (at_table + 0x8000) >> 16, at_table & 0xFFFF
    return [0x3C080000 | high, addiu(8, 8, low - 0x10000 if low & 0x8000 else low), *[sw(0, A0, 4 * i) for i in range(8)],
            0x2C820002, 0x10400008, 0x00041080, 0x00481021, lw(V0, V0, 0), 0x00400008, NOP,  # sltiu, beqz, sll, addu, lw, jr $v0
            sw(A0, A0, 0), JR_RA, NOP, JR_RA, sw(0, A0, 0)]


def test_a_switch_is_followed_only_when_its_table_is_known():
    table = BASE + 0x1000
    words = switch(table)
    cases = {table: BASE + 4 * 17, table + 4: BASE + 4 * 20}

    def read(address, size):
        value = cases.get(address)
        return struct.pack('>I', value) if value is not None and size == 4 else None
    assert kinds(words + body(), read=read) == [(0, len(words), 'body'), (len(words), len(words) + 7, 'function')]
    assert kinds(words + body()) == [] == kinds(words + body(), read=lambda a, n: None)


def test_a_framed_function_after_the_body_is_split_by_itself(tmp_path, monkeypatch):
    leaf = [*RETURNS]
    net, _ = project(tmp_path, monkeypatch, [('f', leaf + body() + body(0x20), 'open', []), ('g', calling(BASE), 'open', [])])
    fixed = boundary_repairs.apply_entry_fixes(net, 'game')['fixed']
    assert [(f['kind'], f['entry']) for f in fixed] == [('split_end', BASE + 12), ('split_end', BASE + 12 + 28)]
    rows = net.project_store(1).all('SELECT vram,size FROM functions WHERE gone_mark IS NULL ORDER BY vram')
    assert [tuple(r) for r in rows] == [(BASE, 12), (BASE + 12, 28), (BASE + 40, 28), (BASE + 68, 28)]
    history = boundary_repairs.audit(net, 'game')['history']
    assert all(h['automatic'] for h in history) and 'nothing in it reaches' in history[0]['evidence']


@pytest.mark.parametrize('tail', [LEAF, STUB + body(), [JR_RA, NOP]])
def test_less_certain_pieces_are_said_and_never_cut(tmp_path, monkeypatch, tail):
    net, _ = project(tmp_path, monkeypatch, [('f', body() + tail, 'open', []), ('g', calling(BASE), 'open', [])])
    assert boundary_repairs.apply_entry_fixes(net, 'game')['fixed'] == []
    said = extent_entries.brief(net, net.project_row('game'), net._function('f', 'game'))
    assert (f'split_function(at="{BASE + 28:#x}")' if tail == [JR_RA, NOP] else
            f'propose_change(function="f", action="split_end", end="0x{BASE + 28:08X}"') in said


def test_a_leaf_other_code_points_at_is_split(tmp_path, monkeypatch):
    at = BASE + 28
    caller = calling(at)
    net, _ = project(tmp_path, monkeypatch, [('f', body() + LEAF, 'open', []), ('g', caller, 'open', [[8, 4, at]])])
    assert [f['entry'] for f in boundary_repairs.apply_entry_fixes(net, 'game')['fixed']] == [at]


def test_a_matched_function_is_left_alone(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [('f', RETURNS + body(), 'matched', []), ('g', calling(BASE), 'open', [])])
    assert boundary_repairs.apply_entry_fixes(net, 'game')['fixed'] == []
    assert extent_entries.brief(net, net.project_row('game'), net._function('f', 'game')) is None


def test_the_evidence_lists_every_cut_and_the_changes_to_propose(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [('f', body() + STUB + body(0x20) + [NOP, NOP] + LEAF + [0xFFFFFFFF], 'open', []),
                                             ('g', calling(BASE), 'open', [])])
    got = str(boundary_evidence.read(net, 'game', 'f'))
    assert 'This extent holds 4 functions' in got
    stub, second, end = BASE + 28, BASE + 36, BASE + 64
    leaf = end + 8
    for step in (f'function="f", action="split_end", end="0x{stub:08X}"',
                 f'function="func_{stub:08X}", action="split_end", end="0x{second:08X}"',
                 f'function="func_{second:08X}", action="split_gap", end="0x{end:08X}", entry="0x{leaf:08X}"',
                 f'function="func_{leaf:08X}", action="adjust", end="0x{leaf + 20:08X}"'):
        assert step in got, step


# ---- the start

C_LT = 0x4604103C  # c.lt.s $f2, $f4
BC1F = 0x45000002


def late_start_words():
    frame = [addiu(SP, SP, -0x18), NOP, BC1F, sw(RA, SP, 0x10), jal(0x80023D58), NOP, lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)]
    lead = [0x3C018010, 0xC4220010, 0x44802000, NOP, C_LT]  # lui $at; lwc1 $f2; mtc1 $zero,$f4; nop; c.lt.s
    return lead, frame


def test_a_compare_scheduled_above_the_frame_moves_the_start_back(tmp_path, monkeypatch):
    lead, frame = late_start_words()
    net, _ = project(tmp_path, monkeypatch, [('p', RETURNS + lead, 'open', []), ('f', frame, 'open', [])])
    said = extent_entries.brief(net, net.project_row('game'), net._function('f', 'game'))
    assert f'action="extend_start", entry="0x{BASE + 12:08X}"' in said and '5 words too late' in said
    assert boundary_repairs.apply_entry_fixes(net, 'game')['fixed'] == [], 'a start is only ever proposed'


def test_no_earlier_start_when_the_words_before_run_or_do_not_set_the_condition(tmp_path, monkeypatch):
    lead, frame = late_start_words()
    for name, before in (('running', [*lead, JR_RA, NOP]), ('unset', RETURNS + lead[:-1] + [NOP])):
        net, _ = project(tmp_path / name, monkeypatch, [('p', before, 'open', []), ('f', frame, 'open', [])])
        assert extent_entries.start_notes(net, net.project_row('game'), net._function('f', 'game'), frame) == [], name


def test_half_of_an_unaligned_doubleword_is_no_first_instruction(tmp_path, monkeypatch):
    stray = [0x38046C69, 0x6E650800]  # text: xori $a0,$zero,..; ldr $a1,..
    net, _ = project(tmp_path, monkeypatch, [('p', RETURNS, 'open', []), ('f', stray + body(), 'open', [])])
    said = extent_entries.brief(net, net.project_row('game'), net._function('f', 'game'))
    assert f'action="trim_start", end="0x{BASE + 20:08X}"' in said
    pair = [0x68850000, 0x6C850007]  # ldl $a1,0($a0); ldr $a1,7($a0): a real unaligned load
    net, _ = project(tmp_path / 'pair', monkeypatch, [('p', RETURNS, 'open', []), ('f', pair + body(), 'open', [])])
    assert extent_entries.brief(net, net.project_row('game'), net._function('f', 'game')) is None
