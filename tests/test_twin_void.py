"""A look-alike's return value goes where the target hands nothing back (app/twin_void.py)."""
from types import SimpleNamespace

from decompnet.app import twin_void

SOURCE = """s32 f(void);
s32 f(void) {
    D = 1;
    go();
        return 4;

    return next(2);
}
"""


def test_the_type_and_the_returns_become_void():
    out = twin_void.source(SOURCE, 'f')
    assert 'void f(void);' in out and 'void f(void) {' in out
    assert 'return 4;' not in out and '{ next(2); return; }' in out
    assert twin_void.source(out, 'f') is None


def test_only_where_the_target_leaves_no_value_of_its_own():
    def flow(*pairs):
        return SimpleNamespace(returns=dict(enumerate(pairs)))
    assert twin_void.returns_nothing(flow((('call', 3, False), None)))
    assert not twin_void.returns_nothing(flow((('int', 4), None)))
    assert not twin_void.returns_nothing(flow())
