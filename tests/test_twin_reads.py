"""A look-alike testing a value where the target tests a member of it, or the other way round (app/twin_reads.py)."""
from types import SimpleNamespace

from decompnet.app import twin_reads

SOURCE = """extern int node;
void f(void) {
    if (node & 0x20) {
        go();
    }
}
"""
LW = 0x8c000000


def test_the_member_the_target_reads_through_the_global_is_written():
    loaded = ((4, True, False), ('address', 'node', 0), 0)
    body = SimpleNamespace(source=SOURCE, flow=SimpleNamespace(loads={0: loaded}))
    there = ((4, True, False), ('address', 0x80010000, 0), 0)
    target = SimpleNamespace(words=[LW, LW])
    flow = SimpleNamespace(loads={0: there, 1: ((4, True, False), ('load', (4, True, False), ('address', 0x80010000, 0), 0), 0x14)})
    [made] = twin_reads.members(body, target, flow, 'f', {0x80010000: 'node'}.get, {'node': 0x80010000}.get)
    assert 'if (*(s32 *) ((s8 *) node + 0x14) & 0x20) {' in made and 'extern int node;' in made


def test_a_branch_taken_the_other_way_negates_its_if():
    beqz, bnez, lui = 0x10400002, 0x14400002, 0x3c020000
    body = SimpleNamespace(source=SOURCE, words=[LW, beqz, 0, lui], pairs={0: 0})
    target = SimpleNamespace(words=[LW, bnez, 0, lui])
    [made] = twin_reads.negated(body, target, {1: 3})
    assert 'if (!(node & 0x20)) {' in made
    assert twin_reads.negated(body, SimpleNamespace(words=[LW, beqz, 0, lui]), {1: 3}) == []
    assert twin_reads.negated(body, SimpleNamespace(words=[LW, bnez, 0, LW]), {1: 3}) == []  # (other code follows)


def test_a_load_the_target_does_not_make_is_taken_out_of_the_source():
    """The donor tests `orig->next`, the function `orig` itself."""
    source = 'int f(Obj *a) {\n    return a->m == (*(struct Node * *)((char *)orig + 0x38));\n}\n'
    loads = lambda n: {i: ((4, True, False), ('param', 0), 0x38) for i in range(n)}  # noqa: E731
    body = SimpleNamespace(source=source, flow=SimpleNamespace(loads=loads(2)))
    assert twin_reads.direct(body, SimpleNamespace(loads=loads(1)), 'f') == [source.replace('(*(struct Node * *)((char *)orig + 0x38))', 'orig')]
    assert twin_reads.direct(body, SimpleNamespace(loads=loads(2)), 'f') == []
