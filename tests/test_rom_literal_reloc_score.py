"""A fixed ROM word must not be penalized just for its symbol spelling."""
from dataclasses import replace

import pytest

from decompnet import scoring
from decompnet.elfobj import FunctionObj, Reloc
from decompnet.rom import desktop_judge, match
from decompnet.rom.desktop_judge import RustJudge
from decompnet.rom.link import LinkResult
from decompnet.rom.symbols import SymbolTable

# The first two instructions are identical linked words. The third uses a
# different register, so a literal-vs-symbol scoring error cannot hide in an
# otherwise exact byte match.
TARGET = bytes.fromhex('3c028000 24c60014 00622021')
CANDIDATE = bytes.fromhex('3c028000 24c60014 00621821')
RELOCS = [(0, match.R_MIPS_HI16, 0x80000014), (4, match.R_MIPS_LO16, 0x80000014)]


def objects():
    rom = match.RomTarget('f', 0x80001000, TARGET, RELOCS)
    target = match.canonical_target(rom, SymbolTable())
    candidate = FunctionObj('f', 'mips', True, CANDIDATE)
    return rom, target, candidate


def test_equal_literal_words_keep_register_difference_only():
    rom, target, candidate = objects()
    assert scoring.diff(target, candidate, native=False).score == 305
    result = LinkResult(candidate, False, linked_code=CANDIDATE)
    shown = match._show_linked_literals(result, rom, SymbolTable())
    assert shown.candidate is not candidate
    assert scoring.diff(target, shown.candidate, native=False).score == 5
    assert not shown.exact
    assert not candidate.relocs


def test_unproven_or_different_words_are_never_relabelled():
    _, target, candidate = objects()
    altered = replace(candidate, code=bytes.fromhex('3c028001 24c60015 00621821'))
    assert match.equivalent_literal_relocs(target, altered) is altered
    relocated = replace(candidate, relocs=[Reloc(0, match.R_MIPS_HI16, 'other', 0),
                                            Reloc(4, match.R_MIPS_LO16, 'other', 0)])
    assert match.equivalent_literal_relocs(target, relocated) is relocated
    short = replace(candidate, code=CANDIDATE[:-4])
    assert match.equivalent_literal_relocs(target, short) is short
    # Other instructions may differ: identical words at the same fixed ROM
    # address still have exactly the target's bytes, without changing verdicts.
    changed = replace(candidate, code=CANDIDATE[:8] + bytes.fromhex('24020001'))
    shown = match.equivalent_literal_relocs(target, changed)
    assert len(shown.relocs) == 2
    assert scoring.diff(target, shown, native=False).score > 0
    named = replace(target, relocs=[Reloc(0, match.R_MIPS_HI16, 'external', 0)])
    assert match.equivalent_literal_relocs(named, candidate) is candidate


def test_link_problems_and_non_rom_targets_do_not_hide_differences():
    rom, target, candidate = objects()
    bad = LinkResult(candidate, False, ['unresolved'], linked_code=CANDIDATE)
    assert match._show_linked_literals(bad, rom, SymbolTable()).candidate is candidate
    row = {'code': CANDIDATE.hex(), 'relocs': [], 'exact': False, 'clean': False,
           'score': 305, 'max_score': 300}
    got, diff, clean = RustJudge._summary(row, rom, target)
    assert not got.relocs and diff.score == 305 and not clean


def test_batch_summary_rescores_proven_words_without_gateway_upgrade(monkeypatch):
    rom, target, _ = objects()
    target.native_judge = True
    def no_second_gateway(*args, **kwargs):
        raise AssertionError('a batch rescore must not acquire a second gateway')
    monkeypatch.setattr(desktop_judge, 'direct_diff', no_second_gateway)
    row = {'code': CANDIDATE.hex(), 'relocs': [], 'exact': False, 'clean': True,
           'score': 305, 'max_score': 300}
    got, diff, clean = RustJudge._summary(row, rom, target)
    assert len(got.relocs) == 2
    assert diff.score == 5 and not diff.bytes_match and clean


def test_batch_keeps_fast_score_when_no_literal_needs_relabelling(monkeypatch):
    rom, target, _ = objects()
    row = {'code': CANDIDATE.hex(), 'relocs': [r.to_json() for r in target.relocs],
           'exact': False, 'clean': True, 'score': 5, 'max_score': 300}
    def unexpected(*args, **kwargs):
        raise AssertionError('ordinary symbolic candidates should retain the batch score')
    monkeypatch.setattr(scoring, 'score', unexpected)
    got, diff, clean = RustJudge._summary(row, rom, target)
    assert got.relocs == target.relocs and diff.score == 5 and clean


def test_existing_symbol_pairs_and_nonzero_addends_are_not_rewritten():
    _, target, candidate = objects()
    existing = replace(candidate, relocs=[Reloc(8, match.R_MIPS_LO16, 'D_80000014', 0)])
    assert match.equivalent_literal_relocs(target, existing) is existing
    addends = replace(target, relocs=[Reloc(0, match.R_MIPS_HI16, 'D_80000014', 1)])
    assert match.equivalent_literal_relocs(addends, candidate) is candidate


def test_shifted_indexed_literal_is_recognized_with_its_signed_low_half():
    words = bytes.fromhex('3c018011 00810821 842285bc')
    extra = bytes.fromhex('24070001')
    address = 0x801085BC
    rom = match.RomTarget('f', 0x80001000, words, [(0, 5, address), (8, 6, address)])
    target = match.canonical_target(rom, SymbolTable())
    candidate = FunctionObj('f', 'mips', True, extra + words)
    linked = LinkResult(candidate, False, ['jump table differs'], linked_code=candidate.code)
    shown = match._show_linked_literals(linked, rom, SymbolTable()).candidate
    assert shown.relocs == [Reloc(4, 5, 'D_801085BC', 0), Reloc(12, 6, 'D_801085BC', 0)]
    assert scoring.diff(target, shown, native=False).score == scoring.PENALTY_INSERTION
    assert not linked.exact and linked.problems == ['jump table differs']

    bad_address = replace(candidate, code=candidate.code[:-4] + bytes.fromhex('842285be'))
    different_index = replace(candidate, code=extra + bytes.fromhex('3c018011 00a10821 842285bc'))
    middle_reloc = replace(candidate, relocs=[Reloc(8, 6, 'external', 0)])
    for different in (bad_address, different_index, middle_reloc):
        assert match.equivalent_literal_relocs(target, different) is different


def test_batch_summary_rescores_shifted_indexed_literals():
    words = bytes.fromhex('3c018011 00810821 842285bc')
    address = 0x801085BC
    rom = match.RomTarget('f', 0x80001000, words, [(0, 5, address), (8, 6, address)])
    target = match.canonical_target(rom, SymbolTable())
    row = {'code': '24070001' + words.hex(), 'relocs': [], 'exact': False, 'clean': False,
           'score': 400, 'max_score': 300}
    shown, diff, clean = RustJudge._summary(row, rom, target)
    assert len(shown.relocs) == 2
    assert diff.score == scoring.PENALTY_INSERTION and not diff.bytes_match and not clean


def unbased(words='3c010021 00000000 c420986c 46000800', symbol='D_0020986C'):
    """A target of a module linked without its KSEG0 bit, and a candidate whose literal the linker placed at `symbol`."""
    rom = match.RomTarget('f', 0x80001000, bytes.fromhex(words), [])
    candidate = FunctionObj('f', 'mips', True, bytes.fromhex('3c010000 00000000 c4200000 46010000'),
                            [Reloc(0, match.R_MIPS_HI16, symbol, 0), Reloc(8, match.R_MIPS_LO16, symbol, 0)])
    return rom, match.canonical_target(rom, SymbolTable()), candidate


def test_a_literal_at_an_address_the_target_has_as_numbers_is_no_difference():
    rom, target, candidate = unbased()
    shown = match._show_linked_literals(LinkResult(candidate, False, linked_code=b''), rom, SymbolTable()).candidate
    assert not shown.relocs and shown.code == bytes.fromhex('3c010021 00000000 c420986c 46010000')
    _, _, elsewhere = unbased(symbol='D_00209870')  # another datum is a difference
    assert match.equivalent_literal_relocs(target, elsewhere) is elsewhere
    assert scoring.score(target, elsewhere, native=False).score == scoring.score(target, shown, native=False).score + 300
    row = {'code': candidate.code.hex(), 'relocs': [r.to_json() for r in candidate.relocs], 'exact': False, 'clean': True,
           'score': 305, 'max_score': 300}
    got, diff, _ = RustJudge._summary(row, rom, target)  # an older gateway's score is made again
    assert not got.relocs and diff.score < 300


def test_only_a_pair_that_makes_the_address_counts():
    for words in ('3c010021 3c010000 c420986c 46000800',  # the register is set again
                  '3c010021 00000000 c440986c 46000800'):  # another base
        _, target, candidate = unbased(words)
        assert match.equivalent_literal_relocs(target, candidate) is candidate
    _, target, candidate = unbased()
    named = replace(target, relocs=[Reloc(8, match.R_MIPS_LO16, 'D_0020986C', 0)])  # the listing has a symbol there
    assert match.equivalent_literal_relocs(named, candidate) is candidate


# A function found after the split has no data relocation: lui $at, 0x8011; addu $at, $at, $a0; lh $v0, -0x7a44($at);
# 9 nops; lw $v1, -0x7a40($at); add.s $f0, $f1, $f0. One `lui` serves an indexed load and one twelve instructions on.
FOUND = [0x3c018011, 0x00240821, 0x842285bc, *[0] * 9, 0x8c2385c0, 0x46000800]


def found(symbol='g_pads', addend=0, high=0x8011, low=0x85bc, far=0x85c0, big_endian=True, **target):
    """A target with its addresses as plain numbers, and a candidate (its last instruction's registers differ, so it is
    no match) whose references to `symbol` linked to these halves."""
    pack = lambda words: b''.join(w.to_bytes(4, 'big' if big_endian else 'little') for w in words)  # noqa: E731
    rom = match.RomTarget('f', 0x80001000, pack(FOUND), target.get('relocs', []), big_endian)
    code = [0x3c010000, 0x00240821, 0x84220000, *[0] * 9, 0x8c230000, 0x46010000]
    linked = [code[0] | high, code[1], code[2] | low, *[0] * 9, code[12] | far, code[13]]
    relocs = [Reloc(0, match.R_MIPS_HI16, symbol, 0), Reloc(8, match.R_MIPS_LO16, symbol, addend),
              Reloc(48, match.R_MIPS_LO16, symbol, addend + 4)]
    return rom, LinkResult(FunctionObj('f', 'mips', big_endian, pack(code), relocs), False, linked_code=pack(linked))


def cost(rom, result):
    shown = match._show_linked_literals(result, rom, SymbolTable())
    assert not shown.exact  # only the diff changes
    return scoring.score(match.canonical_target(rom, SymbolTable()), shown.candidate, native=False).score


REGISTERS = 5  # what the last instruction costs


def test_a_pair_at_an_address_the_target_has_as_numbers_costs_nothing_whatever_its_name():
    for big_endian in (True, False):
        assert cost(*found('g_pads', big_endian=big_endian)) == REGISTERS  # a renamed global
        assert cost(*found('func_80108500', 0xBC, big_endian=big_endian)) == REGISTERS  # symbol+offset


def test_a_wrong_or_half_right_address_still_costs():
    assert cost(*found(far=0x85c4)) == REGISTERS + 150  # one field wrong: the right one is still free
    assert cost(*found(low=0x85be, far=0x85c4)) == REGISTERS + 450  # only the upper half is right
    assert cost(*found(high=0x8012)) == REGISTERS + 450  # only the lower halves are
    assert cost(*found(low=0x85c0, far=0x85bc)) == REGISTERS + 300  # each reads the other's address
    assert cost(*found('?g_pads')) == REGISTERS + 450  # never resolved
    # no linked words of this code (an older gateway's row): as before
    rom, result = found()
    result.linked_code = None
    assert cost(rom, result) == REGISTERS + 450


def test_an_address_the_target_has_a_symbol_for_keeps_its_spelling():
    address = 0x801085BC
    rom, result = found('D_801085BC', relocs=[(0, 5, address), (8, 6, address)])
    shown = match._show_linked_literals(result, rom, SymbolTable()).candidate
    assert {r.offset for r in shown.relocs} >= {0, 8}


def test_a_low_half_belongs_to_the_lui_of_its_own_register():
    # lui $v0, 0x8011; lui $at, 0x8011; lw $a0, 4($v0); lw $a1, 8($at): crediting the later lui alone cost 150
    code = bytes.fromhex('3c028011 3c018011 8c440004 8c250008')
    relocs = [Reloc(at, kind, 'g_pads', addend) for at, kind, addend in ((0, 5, 0), (4, 5, 0), (8, 6, 4), (12, 6, 8))]
    target, candidate = FunctionObj('f', 'mips', True, code), FunctionObj('f', 'mips', True, code, relocs)
    assert not match.equivalent_literal_relocs(target, candidate, linked=code).relocs


def test_a_register_set_again_makes_no_address():
    for between, there in ((0x3c010000, False), (0x00850821, False), (0x44010000, False), (0x00250821, True)):
        code = b''.join(w.to_bytes(4, 'big') for w in (0x3c018011, between, 0x842285bc))
        assert (0x801085BC in match._raw_addresses(FunctionObj('f', 'mips', True, code), 'big')) is there


def test_the_gateway_scores_the_same_pairs_the_same():
    """Python's scorer and the gateway's own comparison of a candidate's code, relocations and linked words."""
    import json
    import subprocess

    from decompnet.app import mcp_gateway
    from decompnet.rom.verifier_link import comparison_input
    program = mcp_gateway.built()
    if program is None:
        pytest.skip('no gateway built')
    cases = [found(big_endian=e, **c) for e in (True, False) for c in (
        {}, {'symbol': 'func_80108500', 'addend': 0xBC}, {'symbol': 'D_801085BC'}, {'far': 0x85c4},
        {'low': 0x85be, 'far': 0x85c4}, {'high': 0x8012}, {'low': 0x85c0, 'far': 0x85bc}, {'symbol': '?g_pads'})]
    requests = []
    for rom, result in cases:
        requests.append({'action': 'compare_linked', 'request': {
            'comparison': comparison_input(match.canonical_target(rom, SymbolTable())),
            'code': result.candidate.code.hex(), 'linked': result.linked_code.hex(), 'clean': True,
            'relocs': [r.to_json() for r in result.candidate.relocs], 'align_branches': True}})
    out = subprocess.run([str(program), 'desktop-judge'], input='\n'.join(map(json.dumps, requests)) + '\n',
                         capture_output=True, text=True, timeout=60, check=True).stdout.splitlines()
    replies = [json.loads(line) for line in out]
    if 'error' in replies[0]:
        pytest.skip('the gateway is older than this checkout')
    assert [r['result']['score'] for r in replies] == [cost(*case) for case in cases]
