import json
import struct
from types import SimpleNamespace

from decompnet.app import double_wrapper_chain
from decompnet.app.capture_followup_repairs import variants


def _program(words):
    return struct.pack(f'>{len(words)}I', *words)


def test_double_wrapper_requires_matched_callees_and_callers_stack_pairs(monkeypatch):
    source = """\
f64 first_pass();
f64 refine(f64, f64);
f64 finish();
void wrapper(f64 a, f64 b, f64 copy, f64 c, f64 d, f64 e) {
    f32 low;
    f32 high;
    f64 gain;
    f64 magnitude;
    copy = b;
    gain = first_pass(a, d, 0.0, (f32) c);
    high = 0.0;
    low = M2C_BITWISE(f32, gain);
    if (d < 0.0) {
        magnitude = -d;
    } else {
        magnitude = d;
    }
    finish(copy, e, 0.0, refine(magnitude, M2C_BITWISE(f64, high)));
}
"""
    pc = 0x80001000
    targets = [0x80002000, 0x80003000, 0x80004000]
    words = [
        0x27BDFFD0, 0xC7A50040, 0xC7A40044, 0xE7AF0038, 0xE7AE003C, 0xC7AE004C,
        0xC7AF0048, 0xAFBF001C, 0xE7A50010, 0x0C000800, 0xE7A40014, 0xC7AF0048,
        0xC7AE004C, 0x44803800, 0x44803000, 0xE7A10020, 0x4626703C, 0xE7A00024,
        0x45000003, 0, 0x10000002, 0x46207307, 0x46207306, 0xC7AF0020, 0xC7AE0024,
        0x0C000C00, 0, 0xC7AD0038, 0xC7AC003C, 0xC7AF0050, 0xC7AE0054, 0xE7A10010,
        0x0C001000, 0xE7A00014, 0x8FBF001C, 0x27BD0030, 0x03E00008, 0,
    ]
    caller_words = [
        0x27BDFF80, 0xAFBF003C, 0xE7B70030, 0xE7B60034, 0xE7B50028, 0xE7B4002C,
        0x8C820004, 0x44876000, 0xC4460004, 0xC4440014, 0x46003221, 0xE7A80014,
        0xE7A90010, 0xC48A01DC, 0xC48B01D8, 0xE7AA001C, 0xE7AB0018, 0x460023A1,
        0xC48401E4, 0xC48501E0, 0x44866800, 0xAFA40080, 0xE7A40024, 0x0C000400,
        0xE7A50020, 0x8FA40080, 0x44808800, 0xC48302C0, 0xC48202C4, 0x44808000, 0x4620103C,
    ]
    caller = dict(vram=pc - 0x100, rom_offset=0x900, relocs=json.dumps([[92, 4, pc]]),
                  target=_program(caller_words))
    fn = dict(name='wrapper', vram=pc, rom_offset=0xa00, target=_program(words),
              relocs=json.dumps([[offset, 4, address] for offset, address in zip((36, 100, 128), targets)]))
    callee_rows = [
        dict(name=name, vram=address, status='matched', matched_source=f'f64 {name}({params}) {{ return a; }}')
        for name, address, params in zip(('first_pass', 'refine', 'finish'), targets,
                                         ('f64 a, f64 b, f64 c', 'f64 a, f64 b', 'f64 a, f64 b, f64 c'))
    ]
    store = SimpleNamespace(all=lambda sql, *args: callee_rows if ' IN ' in sql else [caller])
    net = SimpleNamespace(project_store=lambda _: store,
                          xrefs=lambda _, fn: {'called_by': {fn['vram']: {caller['vram']}}})
    console = SimpleNamespace(big_endian=True)
    proj = dict(id=1)
    facts = double_wrapper_chain.evidence(net, store, proj, console, fn, source)
    assert len(facts) == 1

    def hoist(module, *, source, name):
        assert module == 'uninit_declaration_hoist' and name == 'wrapper'
        assert 'f64 gain = first_pass(a, d, c);' in source
        assert 'return finish(b, e, refine(magnitude, gain));' in source
        return [(module, source.replace('    f64 gain = first_pass(a, d, c);\n    f64 magnitude;',
                                        '    f64 magnitude;\n    f64 gain = first_pass(a, d, c);'))]

    monkeypatch.setattr(double_wrapper_chain.library_registry, 'run_rule', hoist)
    (family, child), = variants(source, 'wrapper', callees=facts[0])
    assert family == double_wrapper_chain.FAMILY
    assert 'f64 wrapper(f64 a, f64 b, f64 c, f64 d, f64 e)' in child
    assert 'f64 magnitude;\n    f64 gain' in child
    assert not variants(source + ' ', 'wrapper', callees=facts[0])

    caller_words[24] += 4
    caller['target'] = _program(caller_words)
    assert not double_wrapper_chain.evidence(net, store, proj, console, fn, source)
    caller_words[24] -= 4
    caller['target'] = _program(caller_words)
    words[33] += 4
    assert not double_wrapper_chain.evidence(net, store, proj, console, {**fn, 'target': _program(words)}, source)
    callee_rows[1]['matched_source'] = 'f64 refine(f64 a, f32 b) { return a + b; }'
    assert not double_wrapper_chain.evidence(net, store, proj, console, fn, source)
