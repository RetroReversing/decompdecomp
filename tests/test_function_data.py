"""function_data: a load or store through a function's name is given the address's own name before drafting."""
from decompnet.app import function_data
from decomprepair.symbols import Symbol, SymbolTable

SYMBOLS = SymbolTable([Symbol('emit', 0x80246D58, 0x208, 'func'), Symbol('camera', 0x80250000, 4, 'data'),
                       Symbol('gTimer', 0x80246DB0, 4, 'data')])
ASM = '''/* 0 */  lui        $at, %hi(emit+0x48)
/* 4 */  sw         $zero, %lo(emit+0x48)($at)
/* 8 */  lui        $v0, %hi(emit+0x58)
/* C */  lw         $v0, %lo(emit+0x58)($v0)
/* 10 */  lui       $a0, %hi(emit)
/* 14 */  addiu     $a0, $a0, %lo(emit)
/* 18 */  jal       emit
/* 1C */  lw        $v1, %lo(camera)($v1)
'''


def test_data_read_through_a_functions_name_takes_the_addresss_own_name():
    out = function_data.named(ASM, SYMBOLS)
    assert '%hi(D_80246DA0)' in out and '%lo(D_80246DA0)($at)' in out
    assert '%hi(gTimer)' in out and '%lo(gTimer)($v0)' in out  # a data symbol already there keeps its name


def test_the_functions_address_calls_and_other_data_keep_their_names():
    out = function_data.named(ASM, SYMBOLS)
    assert '%hi(emit)' in out and '%lo(emit)\n' in out and 'jal       emit' in out and '%lo(camera)' in out
