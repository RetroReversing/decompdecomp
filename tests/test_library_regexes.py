"""The repair package's expressions that froze the app: the safe forms accept the same text, and answer at once."""
import inspect
import random
import re
import subprocess
import sys
from types import SimpleNamespace

import pytest

from decompnet.app import call_evidence, library_regexes
from decomprepair import zero_argument_repairs
from decomprepair.integer_repair_support import IDENT

OLD_SHADOW = r'\b(?:(?:const|volatile|static|register)\s+)*(?:s32|void|(?:struct|union)\s+'+IDENT+r')\s+(?:\(*\s*\**\s*)*x\s*(?=[;=,\[)])'
PAIRS = {  # name: (old, safe, the pieces its text is made of)
    'shadowed': (OLD_SHADOW, OLD_SHADOW.replace(r'\s+(?:\(*\s*\**\s*)*x', r'\s[\s(*]*x'),
                 ['s32 ', 's32', 'struct S', 'x;', 'x', ' ', '\n', '(', '*', ')', 'y']),
    'call_evidence': (r'\s*(?:[A-Za-z_]\w*\s*\**\s*)+', call_evidence._DECLARING.pattern, ['a', 'b1', '1', '_', ' ', '*', '\n', '=', '.']),
    **{f'{module.__name__}.{constant}': (getattr(module, constant).pattern.replace(safe, unsafe, 1), getattr(module, constant).pattern,
                                         ['a', 'b1', '1', 'return', ' ', '*', '(', ')', '[', ']', '=', '\n'])
       for module, constant, unsafe, safe in library_regexes.COMPILED},
    **{module.__name__: (old, safe, ['a', 'b1', '1', ' ', '*', '\n', '(', ')', ',']) for module, patterns in library_regexes.INLINE.items()
       for old, safe in patterns.items()},
}


@pytest.mark.parametrize('name', PAIRS)
def test_a_safe_form_accepts_exactly_the_same_text(name):
    old, safe, pieces = PAIRS[name]
    assert old != safe
    old, safe, rng = re.compile(old), re.compile(safe), random.Random(name)
    found = 0
    for _ in range(20000):
        text = ''.join(rng.choice(pieces) for _ in range(rng.randint(1, 9)))
        for how in ('fullmatch',) if name == 'call_evidence' else ('match', 'fullmatch', 'search'):  # (how it is used)
            a, b = getattr(old, how)(text), getattr(safe, how)(text)
            assert (a and a.span()) == (b and b.span()), (how, text)
            found += a is not None
    assert found > 100  # (the pieces do make text it accepts)


def test_the_library_modules_use_the_safe_forms():
    assert zero_argument_repairs.shadowed is library_regexes.shadowed
    for module, constant, unsafe, safe in library_regexes.COMPILED:
        assert unsafe not in getattr(module, constant).pattern and safe in getattr(module, constant).pattern
    for module, patterns in library_regexes.INLINE.items():
        source = inspect.getsource(module)
        for pattern in patterns:  # still written there, so the replacement is not for a pattern that is gone
            assert pattern.replace(IDENT, '{IDENT}') in source


def test_shadowed_still_finds_every_kind_of_second_declaration():
    def says(body, ignore=None, context='typedef struct { int a; } Node;'):
        return library_regexes.shadowed(SimpleNamespace(body=body, opening=-1), 'x', context, ignore)
    for body in ('s32 x;', 'const s32 *x = 0;', 'void (*x)(void);', 'Node   *  x;', 'struct S x[2];', 'struct { int a; } x;', 's32\n\t\tx;'):
        assert says(body), body
    for body in ('x = 1;', 's32 y;', 's32 xy;', 'f((s32) x + 1);', 'Other x;'):
        assert not says(body), body
    assert not says('s32 x; x = 1;', ignore=(0, 6))


HOSTILE = {
    'shadowed': "z.shadowed(N(body='s32'+' '*400+'other;'+'s32 '+'*('*200+';',opening=-1),'x','')",
    'long name assigned a call': "call_evidence.c_uses('void f(void){'+'a'*400+' = g(1);}','g')",
    'argument_above_store': "argument_above_store._DECLARATION.fullmatch('int'+' '*400+'='); "
                            "argument_above_store._DECLARATION.fullmatch('int'+'*'*400+';')",
    'float_sum_store_fence': "float_sum_store_fence._CALL.search('f('+'a'*400+'=)')",
    'flag_counter_split': "[flag_counter_split.re.match(p,'a'*400+'=') for p in L.INLINE[flag_counter_split]]",
    'loop_global_bound': "[loop_global_bound_member_store.re.sub(p,' ','('+'a'*400+'=)') for p in L.INLINE[loop_global_bound_member_store]]",
}


@pytest.mark.parametrize('name', HOSTILE)
def test_worst_case_text_is_answered_at_once(name):
    """In a process of its own: a search that hangs keeps the interpreter lock, so nothing inside it could time it out."""
    code = ('from types import SimpleNamespace as N\nfrom decompnet.app import call_evidence, library_regexes as L\n'
            'from decomprepair import argument_above_store, flag_counter_split, float_sum_store_fence, '
            'loop_global_bound_member_store, zero_argument_repairs as z\n'+HOSTILE[name])
    subprocess.run([sys.executable, '-c', code], timeout=30, check=True)
