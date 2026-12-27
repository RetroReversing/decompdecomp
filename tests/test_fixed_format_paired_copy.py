import hashlib
from types import SimpleNamespace

from decompnet.app import fixed_format_paired_copy as repair


def test_fixed_format_paired_copy_requires_source_bound_rule_result(monkeypatch):
    source = 'void initialize(void) { original(); }'
    child = 'int untouched;\n\npaired copy child'
    declarations = child.index('paired')
    site = ({'owner': 'main_state', 'child': 'other_state'}, 'on_event', declarations)
    digest = hashlib.sha256(source.encode()).hexdigest()
    fact = f'/* decompdecomp fixed-format paired copy: {digest} title_text */'

    def run(rule, **request):
        assert rule == 'rule:m2c_paired_fpu_word_copy_as_double'
        assert request == dict(source=source, name='initialize', asm='listing', header='header', arch='mips')
        return [('m2c_paired_fpu_word_copy_as_double', child)]

    def find_site(candidate, name, paired):
        assert (candidate, name, paired) == (child, 'initialize', True)
        return site

    monkeypatch.setattr(repair.library_registry, 'run_rule', run)
    monkeypatch.setattr(repair, '_site', find_site)
    assert repair.variants(source + ' ', 'initialize', 'header', fact, 'listing') == []
    assert repair.variants(source, 'initialize', 'header', fact, '') == []
    assert repair.variants(source, 'initialize', 'header', fact + '\n' + fact.replace('title_text', 'duplicate'), 'listing') == []
    [(family, result)] = repair.variants(source, 'initialize', 'header', fact, 'listing')
    assert family == repair.FAMILY
    assert result.startswith(child[:declarations])
    assert 'sprintf(main_state->label, title_text);' in result
    assert 'void (*next)(void);' in result
    assert result.index('main_state->x = other_state->x;') < result.index('main_state->z = other_state->z;')
    assert 'main_state->next = on_event;' in result

    monkeypatch.setattr(repair, '_site', lambda *_args, **_kwargs: None)
    assert repair.variants(source, 'initialize', 'header', fact, 'listing') == []


def test_fixed_format_paired_copy_checks_linked_literal(monkeypatch):
    owner, child, literal, callback, formatter = (0x1000, 0x2000, 0x3000, 0x4000, 0x5000)
    symbols = SimpleNamespace(
        resolve={'app_state': owner, 'next_state': child, 'label_text': literal}.get,
        name_at=lambda _address: ('label_text', 0),
    )
    sdk = {'vram': formatter, 'name': 'sprintf'}
    handler = {'vram': callback, 'name': 'on_event'}
    store = SimpleNamespace(all=lambda *_args: [sdk, handler])
    net = SimpleNamespace(
        reader=lambda *_args: lambda _address, _size: b'LABEL\0',
        symbols=lambda _id: symbols,
        _asm_text=None,
    )
    monkeypatch.setattr(repair, '_site', lambda *_args: (
        {'owner': 'app_state', 'child': 'next_state', 'literal': 'LABEL'}, 'on_event', 0,
    ))
    monkeypatch.setattr(repair, '_linked', lambda _fn: (owner, child, literal, callback, formatter))
    monkeypatch.setattr(repair, '_verified_sdk', lambda _proj, _cfg, row, name: row is sdk and name == 'sprintf')
    monkeypatch.setattr(repair, '_verified_callback', lambda *_args: True)
    args = (net, store, {'id': 1}, {}, SimpleNamespace(big_endian=True), {'name': 'initialize'}, 'source')
    assert len(repair.evidence(*args)) == 1
    net.reader = lambda *_args: lambda _address, _size: b'LABE%s'
    assert repair.evidence(*args) == []
    net.reader = lambda *_args: lambda _address, _size: b'LABEL\0'
    monkeypatch.setattr(repair, '_verified_callback', lambda *_args: False)
    assert repair.evidence(*args) == []
