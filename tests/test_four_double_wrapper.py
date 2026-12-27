import json
import struct
from types import SimpleNamespace

from decompnet.app import four_double_wrapper
from decompnet.app.capture_followup_repairs import variants


def test_four_double_wrapper_checks_linkage_and_composes_existing_rules(monkeypatch):
    source = """\
f64 transform(M2C_UNK, f32, f32, f64);
extern f64 scale;

f64 wrapper(f64 value) {
    f64 result;
    if (value != 0.0) {
        result = transform(0, 1.5f, 0.0f, scale) / 4.0;
    } else {
        result = 0.0;
    }
    return result;
}
"""
    caller, callee, scale = 0x80001000, 0x80002000, 0x80003000
    code = [
        0x44802800, 0x44802000, 0x27BDFFD8, 0x46246032, 0xAFBF0024, 0x45010012,
        0x3C013FF0, 0x44813800, 0x3C018000, 0xC4293000, 0xC4283004,
        0x44803000, 0x44807800, 0x44807000, 0xE7A70010, 0xE7A90018, 0xE7A8001C,
        0x0C000800, 0xE7A60014, 0x3C014010, 0x44815800, 0x44805000, 0x10000004,
        0x462A0083, 0x44801800, 0x44801000, 0, 0x8FBF0024, 0x27BD0028, 0x03E00008,
        0x46201006,
    ]
    relocs = json.dumps([[32, 5, scale], [36, 6, scale], [40, 6, scale + 4], [68, 4, callee]])

    def fn(words):
        return dict(name='wrapper', vram=caller, relocs=relocs, target=struct.pack(f'>{len(words)}I', *words))

    match = dict(name='transform', status='matched',
                 matched_source='f64 transform(f64 a, f64 b, f64 c, f64 d) { return a + b + c + d; }')
    store = SimpleNamespace(all=lambda sql, project, entry: [match] if entry == callee else [])
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=lambda name: scale if name == 'scale' else None))
    proj = dict(id=1)
    console = SimpleNamespace(big_endian=True)
    facts = four_double_wrapper.evidence(net, store, proj, console, fn(code), source)
    assert len(facts) == 1

    def run_rule(rule, **context):
        child = context['source']
        assert 'f64 transform(f64, f64, f64, f64);' in child
        assert 'transform(value, 0, 1.0, scale)' in child
        assert context['asm'] == 'target listing'
        if rule == 'rule:float_divisor_local_int_cast':
            return [(rule.removeprefix('rule:'), child.replace('/ 4.0', '/ (f64)4'))]
        assert rule == 'rule:ido_distinct_double_zero_call_fallback'
        assert '/ (f64)4' in child
        return [(rule.removeprefix('rule:'), child.replace('result = 0.0;', 'result = 0.0f;'))]

    monkeypatch.setattr(four_double_wrapper.library_registry, 'run_rule', run_rule)
    (family, child), = variants(source, 'wrapper', callees=facts[0], asm='target listing')
    assert family == four_double_wrapper.FAMILY
    assert 'result = transform(value, 0, 1.0, scale) / (f64)4;' in child
    assert 'result = 0.0f;' in child
    assert not variants(source + '\n', 'wrapper', callees=facts[0], asm='target listing')

    for at, word in [(6, 0x3C013FE0), (10, 0xC4283008), (18, 0xE7A6001C)]:
        wrong = code.copy()
        wrong[at] = word
        assert not four_double_wrapper.evidence(net, store, proj, console, fn(wrong), source)
    match['matched_source'] = match['matched_source'].replace('f64 d', 'f32 d')
    assert not four_double_wrapper.evidence(net, store, proj, console, fn(code), source)
