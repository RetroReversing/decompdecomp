"""Functions an import cut into pieces are joined whole, and leftover words between functions are left out
(app/cut_entries.py), through the import's own path (boundary_repairs.apply_entry_fixes)."""
import json

import pytest

from decompnet.app import boundary_repairs as repair
from tests.test_entry_fix_apply import A0, BASE, JR_RA, NOP, RA, SP, V0, addiu, calling, j, jal, lw, project, sw

PREV = ('prev', [addiu(V0, 0, 1), addiu(V0, 0, 2), JR_RA, NOP], 'matched', [])  # returns at BASE + 16, 16-aligned
AT = BASE + 16
STRAY_JUMP, STRAY = j(0x80700000), 0x000F5A4F  # leftovers: one reads as a jump, one as no instruction


def framed(*inner):
    return [addiu(SP, SP, -0x18), sw(RA, SP, 0x10), *inner, lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)]


def fixed(net):
    return [(f['kind'], f['function']) for f in repair.apply_entry_fixes(net, 'game')['fixed']]


def extent(net, name):
    row = net._function(name, 'game')
    return row['vram'], row['size'], row['gone_mark'] is None


def pieces(net):
    return [(r['name'], r['size']) for r in net.store.all('SELECT name,size FROM functions WHERE gone_mark IS NULL ORDER BY vram')]


def test_a_function_in_three_pieces_is_joined_whole_not_two_and_one(tmp_path, monkeypatch):
    # a worker loop: a case calls out and runs on into the last piece, which jumps back into the first
    a = [addiu(SP, SP, -0x18), sw(RA, SP, 0x10), 0x10800003, NOP, j(AT + 0x24), NOP]
    b = [lw(A0, SP, 0x10), jal(0x80023D58), NOP]
    c = [jal(0x80023D58), NOP, j(AT + 0x8), NOP]
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('a', a, 'open', []), ('b', b, 'asm', []), ('c', c, 'open', []), ('user', calling(AT), 'open', [])])
    assert fixed(net) == [('adjust', 'a')]
    assert pieces(net) == [('prev', 16), ('a', 4 * 13), ('user', 28)]
    repair.undo(net, 'game', repair.audit(net, 'game')['history'][0]['key'])
    assert [n for n, _ in pieces(net)] == ['prev', 'a', 'b', 'c', 'user']
    assert fixed(net) == []  # an undone join stays undone


def test_a_loop_entered_in_the_middle_keeps_the_piece_before_it(tmp_path, monkeypatch):
    a = [j(AT + 0x14), addiu(V0, 6, 0)]
    b = [0xA0850000, addiu(A0, A0, 1), addiu(V0, 6, 0)]
    c = [0x1440FFFC, addiu(6, 6, -1), JR_RA, NOP]
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('a', a, 'asm', []), ('b', b, 'asm', []), ('c', c, 'asm', []), ('user', calling(AT), 'open', [])])
    assert fixed(net) == [('adjust', 'a')]
    assert extent(net, 'a') == (AT, 36, True)


def test_an_entry_cut_after_its_first_word_gets_the_rest(tmp_path, monkeypatch):
    prev = [addiu(V0, 0, 1), JR_RA, NOP, STRAY_JUMP]
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', prev[:3], 'matched', []), ('gap', prev[3:], 'open', []), ('a', [addiu(SP, SP, -0x18)], 'open', []),
        ('b', framed(jal(0x80023D58), NOP)[1:], 'open', []), ('user', calling(AT), 'open', [])])
    fixed(net)
    assert pieces(net) == [('prev', 12), ('a', 28), ('user', 28)]


def test_leftovers_glued_to_a_functions_first_word_are_cut_and_the_rest_joined(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('glued', [0x18000000, STRAY_JUMP, addiu(SP, SP, -0x18)], 'open', []),
        ('rest', framed(jal(0x80023D58), NOP)[1:], 'open', [])])
    assert [kind for kind, _ in fixed(net)] == ['trim_start', 'adjust']
    assert pieces(net) == [('prev', 16), (f'func_{AT + 8:08X}', 28)]


LEAF = [sw(0, A0, 0), sw(0, A0, 4), JR_RA, addiu(V0, A0, 0)]  # a constructor: no frame of its own


@pytest.mark.parametrize('junk', [[0x53335354], [0x63647472, 0x01495020, 0x53335354]])
def test_leftovers_that_made_a_constructor_look_handwritten_are_cut(tmp_path, monkeypatch, junk):
    prev = [addiu(V0, 0, 1)] * (6 - len(junk)) + [JR_RA, NOP]
    entry = BASE + 32
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', prev, 'matched', []), ('ctor', junk + LEAF, 'asm', []), ('user', calling(entry), 'open', [])])
    assert fixed(net) == [('trim_start', 'ctor')]
    assert (f'func_{entry:08X}', 16) in pieces(net)


@pytest.mark.parametrize('why', ['nothing enters the aligned address', 'the first word is called', 'compiled as it is'])
def test_words_before_an_aligned_address_stay_when_the_entry_is_not_proven(tmp_path, monkeypatch, why):
    first = addiu(V0, 0, 3) if why == 'compiled as it is' else 0x53335354
    target = {'nothing enters the aligned address': 0x80023D58, 'the first word is called': BASE + 28}.get(why, BASE + 32)
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', [addiu(V0, 0, 1)] * 5 + [JR_RA, NOP], 'matched', []), ('ctor', [first, *LEAF], 'asm', []),
        ('user', calling(target), 'open', [])])
    assert fixed(net) == []


@pytest.mark.parametrize('why', ['matched', 'called', 'pointed at', 'called from code no entry holds'])
def test_a_piece_that_is_a_function_of_its_own_is_never_joined(tmp_path, monkeypatch, why):
    a = [addiu(SP, SP, -0x18), sw(RA, SP, 0x10), 0x10800002, NOP]
    b = [jal(0x80023D58), NOP, lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)]
    rows = [PREV, ('a', a, 'open', []), ('b', b, 'matched' if why == 'matched' else 'open', []),
            ('user', calling(AT), 'open', [])]
    if why == 'called':
        rows.append(('other', calling(AT + 16), 'open', []))
    if why == 'pointed at':
        rows.append(('other', [0x3C048000, 0x24841020, JR_RA, NOP], 'open', [[0, 5, AT + 16], [4, 6, AT + 16]]))
    if why == 'called from code no entry holds':
        rows.append(('unknown', [0x0C000000 | (AT + 16) >> 2 & 0x3FFFFFF, NOP, NOP], 'open', []))
    net, _ = project(tmp_path, monkeypatch, rows)
    if why == 'called from code no entry holds':
        with net.store.tx() as db:
            db.execute("DELETE FROM functions WHERE name='unknown'")
    from decompnet.app import cut_entries
    live = [dict(r) for r in net.store.all('SELECT * FROM functions')]
    image, segments = repair._image(net, net.project_row('game'))
    layout = cut_entries.Layout(live, {r['id']: r['relocs'] for r in live}, image, segments, True,
                                stored=repair._Stored(image, True).__contains__)
    row = next(r for r in layout.live if r['name'] == 'a')
    assert cut_entries.whole(layout, row, lambda address, size: None) is None


def test_a_persons_decision_is_only_suggested(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('a', [addiu(SP, SP, -0x18)], 'asm', []), ('b', framed(jal(0x80023D58), NOP)[1:], 'open', []),
        ('user', calling(AT), 'open', [])])
    with net.store.tx() as db:
        db.execute("UPDATE functions SET meta=? WHERE name='a'", (json.dumps({'not_c': {'you': {'why': 'library code'}}}),))
    assert fixed(net) == [] and extent(net, 'a') == (AT, 4, True)
    found = {f['function']: f for f in repair.audit(net, 'game')['findings']}
    assert found['a']['suggested_action'] in ('', 'adjust')


@pytest.mark.parametrize('gap', [[NOP, STRAY, NOP], [NOP, STRAY], [STRAY_JUMP, STRAY, 0x5F476C6F]])
def test_zeros_and_leftovers_between_two_functions_are_left_out(tmp_path, monkeypatch, gap):
    lead = [addiu(V0, 0, 1)] * ((2 - len(gap)) % 4) + [JR_RA, NOP]
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', lead, 'matched', []), ('gap', gap, 'asm', []), ('next', framed(jal(0x80023D58), NOP), 'open', [])])
    assert fixed(net) == [('padding', 'gap')]
    assert json.loads(net._function('gap', 'game')['meta'])['boundary_classification'] == 'padding'


def test_words_at_the_end_of_the_code_are_left_out(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [PREV, ('end', [0x65017908], 'open', [])])
    assert fixed(net) == [('padding', 'end')]


def test_an_empty_function_is_not_leftovers(tmp_path, monkeypatch):
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', [JR_RA, NOP], 'matched', []), ('two', [JR_RA, NOP], 'open', []), ('next', framed(jal(0x80023D58), NOP), 'open', [])])
    assert fixed(net) == [] and extent(net, 'two')[2]


def test_leftovers_at_both_ends_of_a_function_are_cut_off(tmp_path, monkeypatch):
    # `bnel` to nowhere, then a function whose frame opens after a load, then three stray words
    late = [0x3C028010, lw(8, V0, 0x10), *framed(jal(0x80023D58), addiu(A0, 8, 0))]
    prev = [addiu(V0, 0, 1), JR_RA, NOP]
    net, _ = project(tmp_path, monkeypatch, [
        ('prev', prev, 'matched', []), ('f', [0x55801300, *late, 0x626C6518, 0x16000096, 0x66000000], 'open', []),
        ('next', framed(jal(0x80023D58), NOP), 'matched', [])])
    fixed(net)
    assert pieces(net) == [('prev', 12), (f'func_{AT:08X}', 4 * len(late)), ('next', 28)]


def test_a_first_instruction_that_is_also_the_delay_slot_before_it_does_not_block_the_join(tmp_path, monkeypatch):
    # hand-written: `j elsewhere` with no nop, so the called routine right after gives it its delay slot
    before = [addiu(V0, 0, 1), addiu(V0, 0, 2), addiu(V0, 0, 3), j(0x80700000)]
    net, _ = project(tmp_path, monkeypatch, [
        ('before', before, 'asm', []), ('a', [addiu(8, A0, 0)], 'asm', []),
        ('b', [lw(V0, 8, 0), JR_RA, NOP], 'asm', []), ('user', calling(AT), 'open', [])])
    with net.store.tx() as db:  # the entry before holds its delay slot, as the split leaves it
        target = db.execute("SELECT target FROM functions WHERE name='before'").fetchone()[0]
        first = db.execute("SELECT target FROM functions WHERE name='a'").fetchone()[0]
        db.execute("UPDATE functions SET size=20,target=? WHERE name='before'", (target + first,))
    assert ('adjust', 'a') in fixed(net)
    assert extent(net, 'a') == (AT, 16, True) and extent(net, 'before') == (BASE, 20, True)


def test_the_epilogue_after_an_endless_loop_is_joined_to_it(tmp_path, monkeypatch):
    # a thread's loop: GCC still writes the epilogue, which nothing reaches
    loop = [addiu(SP, SP, -0x20), sw(RA, SP, 0x1C), sw(16, SP, 0x18), jal(0x80023D58), NOP, j(AT + 12), NOP]
    tail = [lw(RA, SP, 0x1C), lw(16, SP, 0x18), JR_RA, addiu(SP, SP, 0x20)]
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('loop', loop, 'open', []), ('tail', tail, 'asm', []), ('user', calling(AT), 'open', [])])
    assert fixed(net) == [('join_previous', 'loop')]
    assert pieces(net) == [('prev', 16), ('loop', 44), ('user', 28)]


@pytest.mark.parametrize('why', ['another frame', 'another register', 'called'])
def test_an_epilogue_that_is_not_the_loops_stays(tmp_path, monkeypatch, why):
    loop = [addiu(SP, SP, -0x20), sw(RA, SP, 0x1C), sw(16, SP, 0x18), jal(0x80023D58), NOP, j(AT + 12), NOP]
    tail = [lw(RA, SP, 0x1C), lw(17 if why == 'another register' else 16, SP, 0x18), JR_RA,
            addiu(SP, SP, 0x18 if why == 'another frame' else 0x20)]
    caller = calling(AT + 4 * len(loop) if why == 'called' else AT)
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('loop', loop, 'open', []), ('tail', tail, 'asm', []), ('user', caller, 'open', [])])
    fixed(net)
    assert ('tail', 16) in pieces(net)


def test_a_function_behind_a_stray_word_whose_body_no_entry_holds(tmp_path, monkeypatch):
    # reached only by pointer: the import kept the stray word and the first instruction, and nothing for the rest
    net, _ = project(tmp_path, monkeypatch, [
        PREV, ('glued', [0, 0x04000000, addiu(SP, SP, -0x18)], 'open', []), ('user', calling(0x80023D58), 'open', [])])
    with net.store.tx() as db:  # (move `user` on, so the body's words are in no entry)
        body = [sw(RA, SP, 0x10), jal(0x80023D58), NOP, lw(RA, SP, 0x10), JR_RA, addiu(SP, SP, 0x18)]
        data = (tmp_path / 'rom.z64').read_bytes()
        at = 4 * 7
        (tmp_path / 'rom.z64').write_bytes(data[:at] + b''.join(w.to_bytes(4, 'big') for w in body) + data[at:])
        db.execute("UPDATE functions SET vram=vram+24, rom_offset=rom_offset+24 WHERE name='user'")
        db.execute("UPDATE symbols SET address=address+24 WHERE name='user'")
        config = json.loads(db.execute('SELECT config FROM projects').fetchone()[0])
        config['segments'][0]['rom_end'] += 24
        db.execute('UPDATE projects SET config=?', (json.dumps(config),))
    fixed(net)
    assert pieces(net) == [('prev', 16), (f'func_{AT + 8:08X}', 28), ('user', 28)]


@pytest.mark.parametrize('takes_address', [True, False])
def test_a_variadic_functions_argument_saves_are_given_to_it(tmp_path, monkeypatch, takes_address):
    # the stores of $a2 and $a3 sit before the frame, in no function
    body = [addiu(SP, SP, -0x20), sw(RA, SP, 0x18), addiu(6, SP, 0x2C) if takes_address else NOP, jal(0x80023D58), NOP,
            lw(RA, SP, 0x18), JR_RA, addiu(SP, SP, 0x20)]
    net, _ = project(tmp_path, monkeypatch, [PREV, ('saves', [sw(6, SP, 8), sw(7, SP, 12)], 'open', []),
                                             ('printer', body, 'open', []), ('user', calling(0x80023D58), 'open', [])])
    with net.store.tx() as db:
        db.execute("DELETE FROM functions WHERE name='saves'")
        db.execute("DELETE FROM symbols WHERE name='saves'")
    fixed(net)
    start = AT if takes_address else AT + 8
    assert extent(net, 'printer') == (start, AT + 8 + 4 * len(body) - start, True)
