"""A guard of a look-alike that the target doesn't test is dropped from its condition (app/twin_surplus.py)."""
from decompnet.app import twin_surplus

SOURCE = """void f(void) {
    if ((ready() == 0) && (held() == 0) && (seen(1, 2) == 0)) {
        go();
    }
}
"""


def test_each_operand_calling_a_surplus_callee_is_offered_without():
    [made] = twin_surplus.sources(SOURCE, 'f', {'held'})
    assert 'if ((ready() == 0) && (seen(1, 2) == 0)) {' in made
    [first] = twin_surplus.sources(SOURCE, 'f', {'ready'})
    assert 'if ((held() == 0) && (seen(1, 2) == 0)) {' in first
    [last] = twin_surplus.sources(SOURCE, 'f', {'seen'})
    assert 'if ((ready() == 0) && (held() == 0)) {' in last


def test_nothing_without_a_surplus_call_or_from_a_mixed_chain():
    assert twin_surplus.sources(SOURCE, 'f', set()) == []
    assert twin_surplus.sources(SOURCE, 'f', {'go'}) == []
    assert twin_surplus.sources(SOURCE.replace('&& (seen', '|| (seen'), 'f', {'held'}) == []
