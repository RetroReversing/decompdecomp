"""A machine-made source that does something else than the best it would replace isn't saved as the best
(app/wrong_program.py, arch/mips_run.py, mips_load.py, mips_effects.py). The game here is invented."""
import json
import struct

import pytest

from decompnet import arch, consoles, toolchains
from decompnet.app import wrong_program
from decompnet.app.engine import RomNetwork
from decompnet.arch import mips_call_args, mips_run
from decompnet.elfobj import extract_function
from decompnet.rom.symbols import Symbol

START = 0x80001000
ADDRESSES = {'D_A': 0x80100000, 'D_B': 0x80100010, 'play': 0x80002000, 'stop': 0x80002100, 'say': 0x80002200,
             'D_S': START + 0x100}  # (a string the game holds, inside its one segment)
HEADER = ('typedef int s32; typedef short s16; typedef unsigned char u8; typedef float f32;\n'
          'extern s32 D_A, D_B;\nextern char D_S[];\nvoid play();\nvoid stop(s32);\nvoid say(const char *, s32);\n')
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


def test_a_call_to_a_static_function_beside_this_one_is_no_verdict():
    from decompnet.arch import mips_load

    section = [{'st_shndx': 1, 'st_info': {'type': 'STT_SECTION'}}]
    itself = word(0x0C000000, 0)  # jal to the file's offset 0, where this function starts
    mips_load._patch_code(itself, [(0, 4, 0)], section, 1, 0, START, None)
    assert itself.calls == {0: START}
    jump = word(0x08000002, 0, 0x03E00008, 0)  # j to its own third instruction
    mips_load._patch_code(jump, [(0, 4, 0)], section, 1, 0, START, None)
    assert jump.calls == {0: START + 8}
    with pytest.raises(mips_run.Unsupported):  # jal to offset 0x40: its static helper, not inlined here
        mips_load._patch_code(word(0x0C000010, 0), [(0, 4, 0)], section, 1, 0, START, None)


def test_only_device_registers_keep_their_order():
    # lui $t0,hi ; lw $t1,0($t0) ; lw $t2,4($t0) ; jr $ra, and the same two loads the other way round
    for high, same in ((0x8020, True), (0xA440, False)):
        forth = word(0x3C080000 | high, 0x8D090000, 0x8D0A0004, 0x03E00008, 0x01491021)
        back = word(0x3C080000 | high, 0x8D0A0004, 0x8D090000, 0x03E00008, 0x01491021)
        a, b = (mips_run.run(p, 0, lambda c: 0, devices=consoles.get('n64').device_ranges) for p in (forth, back))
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
    (tmp_path / 'rom.z64').write_bytes(bytes(0x100) + b'%d items\0'.ljust(0x100, b'\0'))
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


NAMED = 'void f(s32 a) {\n    say(D_S, a);\n}\n'
SPELLED = NAMED.replace('D_S', '"%d items"')


def built(net, proj, fn, source):
    """`fn` with `source`'s code as its target, every address the source names by symbol."""
    result = net._compile(proj, HEADER, source, fn)
    assert result.ok, result.log
    program = arch.get('mips').load_compiled(result.obj, 'f', START, ADDRESSES.get)
    words = [w & 0xfc000000 | program.calls[i] >> 2 & 0x3ffffff if i in program.calls else w
             for i, w in enumerate(program.words)]
    target = struct.pack(f'>{len(words)}I', *words)
    relocs = [[r.offset, r.type, {**ADDRESSES, 'f': START}[r.symbol]] for r in extract_function(result.obj, 'f').relocs]
    with net.project_store(proj['id']).tx() as db:
        db.execute('UPDATE functions SET target=?,size=?,n_insns=?,relocs=? WHERE id=?',
                   (target, len(target), len(words), json.dumps(relocs), fn['id']))
    return net.project_store(proj['id']).one('SELECT * FROM functions WHERE id=?', fn['id'])


def test_a_string_of_the_objects_own_is_the_games_where_the_bytes_are(game):
    net, proj, fn = game
    fn = built(net, proj, fn, NAMED)
    other = SPELLED.replace('%d', '%x')
    assert wrong_program.refusal(net, proj, fn, NAMED, SPELLED) is None
    assert 'arguments' in wrong_program.refusal(net, proj, fn, SPELLED, other)
    assert 'arguments' in wrong_program.refusal(net, proj, fn, NAMED, other)


def test_a_variable_of_the_objects_own_is_where_the_target_has_its(game):
    net, proj, fn = game
    fn = built(net, proj, fn, 'void f(s32 a) {\n    D_B = D_A;\n    D_A = a;\n}\n')
    static = 'void f(s32 a) {\n    static s32 count;\n    D_B = count;\n    count = a;\n}\n'
    assert wrong_program.refusal(net, proj, fn, static, 'void f(s32 a) {\n    D_B = D_A;\n    D_A = a;\n}\n') is None
    assert wrong_program.refusal(net, proj, fn, static, static.replace('count = a', 'count = a + 1'))


def test_constants_no_segment_maps_are_read_as_the_judge_reads_them(game, monkeypatch):
    net, proj, fn = game
    # lui $at,0x8009; lwc1 $f0,0($at); lui $at,0x8010; swc1 $f0,0($at); jr $ra; nop
    words = (0x3C018009, 0xC4200000, 0x3C018010, 0xE4200000, 0x03E00008, 0)
    fn = dict(fn, target=struct.pack('>6I', *words),
              relocs=json.dumps([[0, 5, 0x80090000], [4, 6, 0x80090000], [8, 5, 0x80100000], [12, 6, 0x80100000]]))

    def read(address, size):
        return None

    read.own_image = lambda address, size: struct.pack('>f', 2.5) if address == 0x80090000 else None
    monkeypatch.setattr(net, 'reader', lambda *args: read)
    right = 'void f(void) {\n    *(f32 *) &D_A = 2.5f;\n}\n'
    assert 'writes' in wrong_program.refusal(net, proj, fn, right, right.replace('2.5f', '3.5f'))
    # read as an integer it is the same constant
    moved = 'void f(void) {\n    D_A = *(s32 *) 0x80090000;\n}\n'
    assert wrong_program.refusal(net, proj, fn, right, moved) is None


@pytest.mark.parametrize('part', ['reader', 'symbols', 'project_store'])
def test_a_fault_in_the_check_neither_loses_the_attempt_nor_fails_the_save(game, monkeypatch, part):
    net, proj, fn = game
    autopilot, _ = net.local_agent('autopilot')

    def broken(*args):
        raise OSError('disk read failed')

    if part == 'project_store':  # (only the check's own reading of the database)
        monkeypatch.setattr(wrong_program, 'refusal', broken)
    else:
        monkeypatch.setattr(net, part, broken)
    with net.project_store(proj['id']).tx() as db:
        db.execute('UPDATE functions SET best_source=?,best_score=900 WHERE id=?', (TRUTH, fn['id']))
    fn = net.store.one('SELECT * FROM functions WHERE id=?', fn['id'])
    assert wrong_program.checked(net, fn, autopilot, 100, OTHER_VARIABLE) is None
    if part != 'project_store':
        assert wrong_program.refusal(net, proj, fn, TRUTH, OTHER_VARIABLE) is None


@pytest.mark.parametrize('source', [
    'void f(s32 a) {',
    '/* 0x80001000 */ void f(s32 a) {',
    'void // nothing comes back\nf(s32 a) {',
    '__attribute__((section(".late"))) void f(s32 a) {',
    'static __attribute__((noinline))\nvoid /* it saves */ f(s32 a) {',
])
def test_the_result_is_read_past_comments_and_attributes(source):
    assert wrong_program._returns(source, 'f') is None


def test_a_nan_is_one_nan_and_a_float_moved_to_a0_leaves_no_float_argument():
    # mtc1 $a0,$f2 ; mtc1 $a1,$f4 ; mul.s $f0,$f2,$f4 ; swc1 $f0,0($a2), and the factors the other way round
    one, two = (jr_ra(0x44841000, 0x44852000, mul, 0xE4C00000) for mul in (0x46041002, 0x46022002))
    for seed in range(40):
        assert run(one, seed).final == run(two, seed).final
    assert mips_run._bits(float('nan')) == 0x7fbfffff
    # lui $t0,0xbf80 ; mtc1 $t0,$f12 ; mfc1 $a0,$f12 ; jal ; nop: the value is the integer argument
    moved = jr_ra(0x3C08BF80, 0x44886000, 0x44046000, 0x0C000800, 0)
    assert run(moved).events[0][3] == (None, None)


def test_only_an_address_the_code_spells_out_is_a_devices():
    device = consoles.get('n64').device_ranges
    made = (mips_run.value(mips_run.rnd(seed, 'x')) for seed in range(20000))
    assert not any(first <= v < past for v in made for first, past in device)


def test_an_overlays_reference_is_its_loader_record():
    assert consoles.get('n64').overlay_binding('uso_1F_sym_3__ref2') == 'uso_1F_sym_3'
    assert consoles.get('n64').overlay_binding('D_8005FED0') == 'D_8005FED0'


def test_a_fault_in_the_interpreter_still_leaves_the_listing_to_decide(game, monkeypatch):
    net, proj, fn = game
    monkeypatch.setattr(mips_run, 'run', lambda *args, **kw: 1 / 0)
    assert 'call' in wrong_program.refusal(net, proj, fn, TRUTH, NO_CALL)


def test_what_a_call_is_passed_is_read_from_the_code():
    jal = 0x0C000800
    one, two, three = 0x24040001, 0x24050002, 0x24060003      # addiu $a0/$a1/$a2,$zero,n
    stack = 0xAFA20010                                          # sw $v0,0x10($sp)
    four = 0x24070004                                           # addiu $a3,$zero,4

    def passed(*code, how=mips_call_args.passed):
        return how(list(code), {}, {i: 'g' for i, w in enumerate(code) if w == jal})

    assert passed(one, two, jal, three) == {'g': [3]}             # (the delay slot sets the third)
    assert passed(one, two, three, four, jal, stack) == {'g': [5]}
    # a register set before the call before is lost with it
    assert mips_call_args.passed([three, jal, 0, one, jal, two], {}, {4: 'g'}) == {'g': [2]}
    # one the code also reads is a temporary for all this knows: sw $a2,0($a1)
    assert passed(one, two, three, 0xACA60000, jal, 0) == {'g': [1]}
    # set on one way to the call only: beq $v0,$zero,+2 ; nop ; addiu $a0
    assert passed(0x10400002, 0, one, jal, 0) == {'g': [0]}
    # a likely branch runs its slot when taken: the way past it has no $a1
    assert passed(0x54400002, two, 0, jal, one) == {'g': [1]}
    # `daddu $a1,$s0,$zero` is a move, and a saved register put on the stack is no argument
    assert passed(one, 0x0200282D, jal, 0) == {'g': [2]}
    assert passed(0xAFB00010, one, two, three, four, jal, 0) == {'g': [4]}
    assert passed(one, two, three, 0xACA60000, jal, 0, how=mips_call_args.unread) == {'g': [1]}
    # $a0 handed on untouched: the registers set after it show it is passed
    assert passed(two, jal, three) == {'g': [3]}
    # each call of one callee is counted, fewest first
    assert mips_call_args.passed([one, two, jal, 0, one, jal, 0], {}, {2: 'g', 5: 'g'}) == {'g': [1, 2]}


def test_a_64_bit_move_is_run():
    # daddu $v0,$a0,$zero
    moved, added = jr_ra(0x0080102D), jr_ra(0x00801021)
    assert run(moved).final == run(added).final


def test_a_best_wrong_on_every_input_still_protects_what_it_gets_right(game):
    net, proj, fn = game
    wrong_everywhere = TRUTH.replace('a + 4', 'a + 5')
    assert wrong_program.refusal(net, proj, fn, wrong_everywhere, TRUTH) is None
    both = wrong_everywhere.replace('0xA0', '1')
    assert 'arguments' in wrong_program.refusal(net, proj, fn, wrong_everywhere, both)
    # as often wrong, somewhere else: nothing says which is closer
    elsewhere = TRUTH.replace('D_A = a', 'D_A = a + 1')
    assert wrong_program.refusal(net, proj, fn, wrong_everywhere, elsewhere) is None


@pytest.mark.parametrize('arguments, fewer', [('b, 0xA0, 1', 'b, 0xA0'), ('b, 0xA0, a, 2, 7', 'b, 0xA0, a, 2')])
def test_an_argument_the_target_passes_is_not_left_out(game, arguments, fewer):
    net, proj, fn = game
    truth = TRUTH.replace('play(b, 0xA0)', f'play({arguments})')
    fn = built(net, proj, fn, truth)
    dropped = truth.replace(f'play({arguments})', f'play({fewer})')
    reader = arch.get('mips')
    objects = [net._compile(proj, HEADER, source, fn).obj for source in (truth, dropped)]
    check = wrong_program.dropped_arguments
    assert 'arguments' in check(net, proj, fn, reader, *objects, truth, dropped)
    # never the matching source, and never one that passes as few as the best does
    assert check(net, proj, fn, reader, *objects[::-1], dropped, truth) is None
    assert check(net, proj, fn, reader, objects[1], objects[1], dropped, dropped) is None
    assert wrong_program.refusal(net, proj, fn, truth, dropped)


def test_one_call_that_lost_an_argument_does_not_hide_behind_another_that_passes_more(game):
    """Indirect calls share one key and a function often calls a callee twice: the most passed at any call hid a drop."""
    net, proj, fn = game
    truth = TRUTH.replace('play(b, 0xA0)', 'play(b, 0xA0); play(b, 1, 2)')
    fn = built(net, proj, fn, truth)
    dropped = truth.replace('play(b, 0xA0)', 'play(b)')
    reader = arch.get('mips')
    objects = [net._compile(proj, HEADER, source, fn).obj for source in (truth, dropped)]
    check = wrong_program.dropped_arguments
    assert 'arguments' in check(net, proj, fn, reader, *objects, truth, dropped)
    assert check(net, proj, fn, reader, *objects[::-1], dropped, truth) is None
