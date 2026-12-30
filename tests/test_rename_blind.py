import json

from decompnet.app import rename_blind

SYMBOLS = (('D_80009000', 0x80009000, 16, 'data'), ('helper', 0x80002000, 8, 'func'), ('own', 0x80001000, 8, 'func'))
FN = {'relocs': json.dumps([[0, 4, 0x80002000], [4, 5, 0x80009004]]), 'vram': 0x80001000, 'size': 8}


def test_names_read_as_the_addresses_they_stand_for():
    old = 'void func_80002000(void); /* func_80002000 */'
    new = 'void helper(void); /* helper */'
    assert rename_blind.text(old, SYMBOLS) == rename_blind.text(new, SYMBOLS)
    assert rename_blind.text('int helperCount;', SYMBOLS) == 'int helperCount;'


def test_only_what_a_function_reaches_is_compared_and_those_keep_their_names():
    unrelated = (*SYMBOLS, ('elsewhere', 0x80005000, 4, 'data'))
    assert rename_blind.reached(unrelated, FN) == list(SYMBOLS)
    assert rename_blind.reached(unrelated, {**FN, 'relocs': 'not a list of triples['}) == list(unrelated)
