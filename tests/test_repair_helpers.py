"""The repair families also run on the static helpers a candidate inlines."""
from decompnet.app import draft_repairs, library_registry

SOURCE = """static inline u32 Unused(u32 a) { return a; }
static inline u32 Pick(u32 a) {
    return a + 1;
}
static inline u32 RandRange(u32 a, u32 b) {
    u32 d;
    if (a < b) {
        d = b - a;
        return randModulo(randNext(), d) + Pick(a);
    }
    d = a - b;
    return randModulo(randNext(), d) + b;
}

void sub_08013A0C(SpeedObj *obj) {
    obj->x = RandRange(obj->lo, obj->hi);
    obj->RandRange2(1);
}
"""


def test_the_helpers_a_function_calls_and_theirs():
    assert library_registry.helpers(SOURCE, 'sub_08013A0C') == ['RandRange', 'Pick']
    assert library_registry.helpers(SOURCE, 'sub_missing') == []
    assert library_registry.helpers('void f(void) { g(); }', 'f') == []


def test_a_family_given_the_helpers_name_edits_the_helper_in_the_whole_file():
    def children(name):
        labels = draft_repairs.Labels()
        texts = draft_repairs.variants(SOURCE, name, 'arm', '', ['-O2'], labels, limit=None)
        return dict(draft_repairs.pairs(texts, labels))

    assert 'local_web_split' not in children('sub_08013A0C')
    child = children('RandRange')['local_web_split']
    assert 'void sub_08013A0C(SpeedObj *obj)' in child and child != SOURCE
