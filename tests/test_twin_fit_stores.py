"""The look-alike fit (app/twin_adapt.py) keeps the stores the target makes."""
from types import SimpleNamespace

from decompnet.app import twin_adapt


def test_a_source_that_lost_a_store_the_target_makes_is_not_taken():
    """The line's instructions lined up with none (the store sat in a call's delay slot) and dropping it scored closer."""
    store_word, store_frame, nop = 0xac620000, 0xafbf0014, 0  # sw $v0,($v1); sw $ra,0x14($sp)
    fit = twin_adapt.Fit.__new__(twin_adapt.Fit)
    fit.target = SimpleNamespace(words=[store_frame, store_word, store_word])

    def body(*words, exact=False):
        return SimpleNamespace(words=list(words), exact=exact)
    assert fit._keeps(body(nop))  # (nothing to keep yet)
    fit.floor = fit._stores([store_frame, store_word])
    assert fit._keeps(body(store_word)) and not fit._keeps(body(store_frame, nop))
    assert fit._keeps(body(nop, exact=True))
    fit.floor = fit.floor | fit._stores([store_word] * 3)
    assert not fit._keeps(body(store_word)) and fit._keeps(body(store_word, store_word))  # (no more than the target's)
