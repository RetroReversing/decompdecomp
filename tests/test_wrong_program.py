"""A machine-made source that does something else than the best it would replace isn't saved as the best
(app/wrong_program.py, arch/mips_run.py, mips_load.py, listing_effects.py). The game here is invented."""
import json
import struct

import pytest

from decompnet import arch, toolchains
from decompnet.app import wrong_program
from decompnet.app.engine import RomNetwork
from decompnet.arch import mips_run
from decompnet.elfobj import extract_function
from decompnet.rom.symbols import Symbol

START = 0x80001000
ADDRESSES = {'D_A': 0x80100000, 'D_B': 0x80100010, 'play': 0x80002000, 'stop': 0x80002100}
HEADER = ('typedef int s32; typedef short s16; typedef unsigned char u8; typedef float f32;\n'
          'extern s32 D_A, D_B;\nvoid play(s32, s32);\nvoid stop(s32);\n')
TRUTH = 'void f(s32 a, s32 b) {\n    if (a > 2) {\n        D_A = a;\n        play(b, 0xA0);\n    } else {\n        stop(b);\n    }\n    D_B = a + 4;\n}\n'
RIGHT = TRUTH.replace('a > 2', '2 < a').replace('a + 4', '4 + a')
OTHER_VARIABLE = TRUTH.replace('D_A = a', 'D_A = b')
OTHER_CONSTANT = TRUTH.replace('0xA0', '1')
NO_CALL = TRUTH.replace('        stop(b);\n', '')


def word(*w):
    return mips_run.Program(list(w), START)


def jr_ra(*before):
    return word(*before, 0x03E00008, 0)  # jr $ra; nop


def run(program, seed=1, **kw):
    return mips_run.run(program, seed, lambda callee: 2, **kw)


def test_two_allocations_of_the_same_work_look_the_same():
    # addu $v0,$a0,$a1 ; sw $v0,0($a2)   against the same through $t0 and a frame slot
    one = jr_ra(0x00851021, 0xACC20000)
    two = jr_ra(0x27BDFFF8, 0x00854021, 0xAFA80000, 0x8FA20000, 0xACC20000, 0x27BD0008)
    assert mips_run.difference(run(one), run(two), 'int') is None
    stored = jr_ra(0x00851021, 0xACC40000)  # sw $a0 instead of the sum
    assert mips_run.difference(run(one), run(stored), 'int') == 'writes'
    assert mips_run.difference(run(one), run(two), None) is None


def test_the_result_counts_only_as_wide_as_it_is_declared():
    add = jr_ra(0x24820100)   # addiu $v0,$a0,0x100
    move = jr_ra(0x24820000)  # addiu $v0,$a0,0
    assert mips_run.difference(run(add), run(move), 'int') == 'result'
    assert mips_run.difference(run(add), run(move), 'char') is None
    assert mips_run.difference(run(add), run(move), None) is None


def test_a_loop_that_no_longer_ends_is_a_difference():
    once = jr_ra()
    forever = word(0x1000FFFF, 0, 0x03E00008, 0)  # b .  ; nop
    assert mips_run.difference(run(once), run(forever), None) == 'does not end'


def test_little_endian_memory_and_unaligned_words():
    # lwl $t0,3($a0); lwr $t0,0($a0); sw $t0,0($a1)   is   lw $t0,0($a0); sw $t0,0($a1)  when $a0 is aligned
    unaligned = jr_ra(0x88880003, 0x98880000, 0xACA80000)
    aligned = jr_ra(0x8C880000, 0, 0xACA80000)
    for program in (unaligned, aligned):
        program.big = False
    assert run(unaligned).final == run(aligned).final


def test_a_buffer_with_nothing_at_its_start_is_not_compared_by_what_lies_after_it():
    # addiu $sp,-32 ; sw $a1,20($sp) (another local, 4 past the buffer at 16) ; jal ; addiu $a0,$sp,16
    near = jr_ra(0x27BDFFE0, 0xAFA50014, 0x0C000800, 0x27A40010)
    far = jr_ra(0x27BDFFE0, 0xAFA5001C, 0x0C000800, 0x27A40010)
    near, far = (word(*p.words[:4], 0x27BD0020, *p.words[4:]) for p in (near, far))
    assert run(near).events[0][4] == run(far).events[0][4] == (None,)


def test_the_low_half_of_an_address_is_paired_in_the_order_of_the_relocation_table():
    from decompnet.arch import mips_load

    # lui $a2,%hi(first) ; lui $a3,%hi(second) ; addiu $a3,%lo(second) ; addiu $a2,%lo(first)
    program = word(0x3C060000, 0x3C070000, 0x24E70000, 0x24C60000)
    addresses = [0x800B0000, 0x801C0000]
    relocs = [(0, 5, 0), (4, 5, 1), (8, 6, 1), (12, 6, 0)]
    symbols = [{'st_shndx': 0, 'st_info': {'type': 'STT_OBJECT'}}] * 2
    mips_load._patch_code(program, relocs, symbols, 1, 0, START, addresses.__getitem__)
    assert [w & 0xffff for w in program.words] == [0x800B, 0x801C, 0, 0]
    # a `lui` further down the function than the low half it belongs to (a loop's delay slot) still gets its half:
    program = word(0x24C60000, 0x3C060000)
    mips_load._patch_code(program, [(4, 5, 0), (0, 6, 0)], symbols, 1, 0, START, addresses.__getitem__)
    assert program.words[1] & 0xffff == 0x800B


def test_only_device_registers_keep_their_order():
    # lui $t0,hi ; lw $t1,0($t0) ; lw $t2,4($t0) ; jr $ra, and the same two loads the other way round
    for high, same in ((0x8020, True), (0xA440, False)):
        forth = word(0x3C080000 | high, 0x8D090000, 0x8D0A0004, 0x03E00008, 0x01491021)
        back = word(0x3C080000 | high, 0x8D0A0004, 0x8D090000, 0x03E00008, 0x01491021)
        a, b = (mips_run.run(p, 0, lambda c: 0, volatile=True) for p in (forth, back))
        assert (mips_run.difference(a, b, 'int') is None) is same


def test_what_is_left_in_a_float_register_is_no_argument_where_a0_is_set_up():
    # jal ; addiu $a0,$zero,1 ; lui $t0,0xbf80 ; mtc1 $t0,$f12 ; jal ; addiu $a0,$zero,2 (and without the mtc1)
    left = jr_ra(0x0C000800, 0x24040001, 0x3C08BF80, 0x44886000, 0x0C000800, 0x24040002)
    none = jr_ra(0x0C000800, 0x24040001, 0x3C08BF80, 0x00000000, 0x0C000800, 0x24040002)
    assert run(left).events[1][3] == run(none).events[1][3] == (None, None)
    # with $a0 left alone the same value is the call's first argument
    passed = jr_ra(0x0C000800, 0x24040001, 0x3C08BF80, 0x44886000, 0x0C000800, 0x00000000)
    assert run(passed).events[1][3] == (0xBF800000, None)


def test_an_instruction_it_cannot_follow_is_no_verdict():
    with pytest.raises(mips_run.Unsupported):
        run(jr_ra(0x0085102D))  # daddu


@pytest.mark.parametrize('name,code,callees', [
    # str r0,[r1]; bl 0x8000010 ; str r0,[sp]; bx lr
    ('arm', struct.pack('<4I', 0xE5810000, 0xEB000001, 0xE58D0000, 0xE12FFF1E), 1),
    ('ppc', struct.pack('>4I', 0x90640000, 0x48000009, 0x90610008, 0x4E800020), 1),
])
def test_calls_and_stores_outside_the_frame_are_counted_on_arm_and_powerpc(name, code, callees):
    read = arch.get(name).listing_effects
    counted = read(code, {}, lambda symbol: symbol, name == 'ppc', 0x8000000)
    assert sum(n for key, n in counted.items() if key[0] == 'call') == callees
    assert sum(n for key, n in counted.items() if key[0] == 'store') == 1
    named = read(code, {4: (1, 'play', 0)}, lambda symbol: symbol, name == 'ppc', 0x8000000)
    assert named['call', 'play'] == 1


def test_an_unaligned_copy_that_is_gone_is_further_from_the_target():
    read = arch.get('mips').listing_effects

    def words(*w):
        return struct.pack(f'>{len(w)}I', *w)

    # lwl $t0,0($a0); lwr $t0,3($a0); swl $t0,0($sp); swr $t0,3($sp); jr $ra; nop
    copied = words(0x88880000, 0x98880003, 0xABA80000, 0xBBA80003, 0x03E00008, 0)
    target = read(copied, {}, lambda name: name, True)
    gone = read(words(0x03E00008, 0), {}, lambda name: name, True)
    assert target['unaligned', 'load'] == 1 and target['unaligned', 'store'] == 1
    assert wrong_program.distances(target, target, gone)['unaligned'] == (0, 2)
    # m2c's macro with nothing to define it compiles as a call: it stands for the copy
    macro = read(words(0x0C000000, 0, 0x03E00008, 0), {0: (4, 'M2C_UNALIGNED32', 0)}, lambda name: name, True)
    assert macro['unaligned', 'load'] == 1 and not any(key[0] == 'call' for key in macro)
    assert wrong_program.distances(target, macro, gone)['unaligned'] == (1, 2)


@pytest.fixture
def game(tmp_path):
    if not toolchains.installed('gcc-2.7.2-kmc'):
        pytest.skip('needs gcc-2.7.2-kmc')
    net = RomNetwork(tmp_path / 'app.db', tmp_path)
    cfg = {'kind': 'rom', 'platform': 'n64', 'big_endian': True, 'gp': 0,
           'compiler': {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-G0', '-mips3', '-mgp32', '-mfp32', '-O2']},
           'rom': {'file': 'rom.z64', 'sha1': 'homemade-wrong-program'},
           'segments': [{'name': 'main', 'rom_start': 0, 'rom_end': 0x200, 'vram': START}]}
    (tmp_path / 'rom.z64').write_bytes(bytes(0x200))
    with net.store.tx() as db:
        pid = db.execute('INSERT INTO projects(slug,name,root,arch,big_endian,config) VALUES(?,?,?,?,?,?)',
                         ('wrong', 'Wrong', str(tmp_path), 'mips', 1, json.dumps(cfg))).lastrowid
        db.execute('INSERT INTO context_versions(project_id,version,header) VALUES(?,?,?)', (pid, 1, HEADER))
        db.execute('INSERT INTO functions(project_id,name,vram,rom_offset,size,n_insns,target,asm,relocs) '
                   'VALUES(?,?,?,?,?,?,?,?,?)', (pid, 'f', START, 0, 4, 1, b'\0' * 4, '', '[]'))
        for symbol, address in {**ADDRESSES, 'f': START}.items():
            db.execute('INSERT INTO symbols(project_id,name,address,size,kind) VALUES(?,?,?,?,?)',
                       (pid, symbol, address, 4, 'object' if symbol[0] == 'D' else 'func'))
    proj = net.project_row('wrong')
    # the target: the true C's code, linked where the game has it
    built = net._compile(proj, HEADER, TRUTH, net.store.one('SELECT * FROM functions WHERE project_id=?', pid))
    assert built.ok, built.log
    table = {s: Symbol(s, a, 4, 'func') for s, a in {**ADDRESSES, 'f': START}.items()}
    program = arch.get('mips').load_compiled(built.obj, 'f', START, lambda s: table[s].address if s in table else None)
    words = list(program.words)
    for i, to in program.calls.items():
        words[i] = words[i] & 0xfc000000 | (to >> 2) & 0x3ffffff
    target = struct.pack(f'>{len(words)}I', *words)
    relocs = [[r.offset, r.type, table[r.symbol].address] for r in extract_function(built.obj, 'f').relocs if r.symbol in table]
    with net.store.tx() as db:
        db.execute('UPDATE functions SET target=?,size=?,n_insns=?,relocs=? WHERE project_id=?',
                   (target, len(target), len(words), json.dumps(relocs), pid))
    fn = net.store.one('SELECT * FROM functions WHERE project_id=?', pid)
    return net, proj, fn


def test_only_a_source_that_does_what_the_target_does_replaces_one_that_does(game):
    net, proj, fn = game
    assert wrong_program.refusal(net, proj, fn, TRUTH, RIGHT) is None
    for wrong, what in ((OTHER_VARIABLE, 'writes'), (OTHER_CONSTANT, 'arguments'), (NO_CALL, 'calls')):
        assert what in wrong_program.refusal(net, proj, fn, TRUTH, wrong), wrong
    # a best that is itself another program protects nothing
    assert wrong_program.refusal(net, proj, fn, OTHER_VARIABLE, RIGHT) is None


def test_with_no_best_to_protect_a_draft_that_does_what_the_target_does_stands_for_it(game):
    net, proj, fn = game
    drafted = dict(fn, seed=TRUTH)
    for best in (None, 'this does not compile'):
        assert 'arguments' in wrong_program.refusal(net, proj, drafted, best, OTHER_CONSTANT)
        assert wrong_program.refusal(net, proj, drafted, best, RIGHT) is None
        # a draft that is itself another program protects nothing
        assert wrong_program.refusal(net, proj, dict(fn, seed=NO_CALL), best, OTHER_CONSTANT) is None
        assert wrong_program.refusal(net, proj, dict(fn, seed=None), best, OTHER_CONSTANT) is None


def test_where_the_code_cannot_be_run_the_listing_decides(game, monkeypatch):
    net, proj, fn = game
    monkeypatch.setattr(wrong_program, 'behaviour', lambda *args: None)
    assert wrong_program.refusal(net, proj, fn, TRUTH, RIGHT) is None
    assert 'call' in wrong_program.refusal(net, proj, fn, TRUTH, NO_CALL)
    assert wrong_program.refusal(net, proj, fn, NO_CALL, TRUTH) is None


def test_the_recorder_keeps_the_best_and_the_refused_attempt_stays_in_history(game):
    net, proj, fn = game
    autopilot, _ = net.local_agent('autopilot')
    you, _ = net.local_agent('you')

    def row():
        return net.store.one('SELECT * FROM functions WHERE id=?', fn['id'])

    net._record(row(), autopilot, 900, TRUTH, 1)
    best = row()['best_source']
    assert best
    net._record(row(), autopilot, 100, OTHER_VARIABLE, 1)
    assert (row()['best_source'], row()['best_score']) == (best, 900)
    assert net.store.one('SELECT count(*) AS n FROM attempts WHERE function_id=? AND score=100', fn['id'])['n'] == 1
    # a model's or the user's own C is theirs
    net._record(row(), autopilot, 95, RIGHT, 1)
    assert row()['best_score'] == 95
    net._record(row(), you, 90, OTHER_VARIABLE, 1)
    assert row()['best_score'] == 90


def test_a_function_without_a_best_gets_none_that_does_something_else_than_its_draft(game):
    net, proj, fn = game
    autopilot, _ = net.local_agent('autopilot')
    with net.project_store(proj['id']).tx() as db:
        db.execute('UPDATE functions SET seed=? WHERE id=?', (TRUTH, fn['id']))

    def row():
        return net.store.one('SELECT * FROM functions WHERE id=?', fn['id'])

    net._record(row(), autopilot, 100, OTHER_VARIABLE, 1)
    assert not row()['best_source'] and row()['best_score'] is None
    net._record(row(), autopilot, 900, RIGHT, 1)
    assert row()['best_score'] == 900
