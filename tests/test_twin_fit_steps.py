"""The look-alike fit keeps the steps of a loop's variables (app/twin_unset.py)."""
from decompnet.app import twin_unset

SOURCE = """void f(int n) {
    int i;
    char *p;

    p = D;
    i = 0;
    do {
        use(p);
        i += 1;
        p = (char *) ((s8 *) p + 0xA0);
    } while (i < n);
    n += 1;
}
"""


def test_the_steps_of_the_loops():
    assert twin_unset.stepped(SOURCE, 'f') == {'i', 'p'}
    assert twin_unset.stepped(SOURCE.replace('i += 1;', 'i++;'), 'f') == {'i', 'p'}


def test_a_step_that_went_while_its_name_is_still_read():
    steps = twin_unset.stepped(SOURCE, 'f')
    assert twin_unset.unstepped(SOURCE, 'f', steps) == set()
    assert twin_unset.unstepped(SOURCE.replace('        p = (char *) ((s8 *) p + 0xA0);\n', ''), 'f', steps) == {'p'}
    gone = SOURCE.replace('        p = (char *) ((s8 *) p + 0xA0);\n', '').replace('char *p;', '').replace('p = D;', '').replace('use(p)', 'use(D)')
    assert twin_unset.unstepped(gone, 'f', steps) == set()
