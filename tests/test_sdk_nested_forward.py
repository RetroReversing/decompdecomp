import hashlib
import json
import struct
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, sdk_functions, sdk_nested_forward, source_assembly
from decompnet.seeds import M2C_MACROS

SOURCE = M2C_MACROS + """
s32 library_value(void **, void **);
extern void *state;
extern void *active;
extern M2C_UNK advance;

void tick(void) {
    void *temp;
    if (M2C_FIELD(state, s32 *, 0x8) <= 0) {
        temp = M2C_FIELD(state, void **, 0x4);
        active = temp;
        M2C_FIELD(temp, u16 *, 0x10) = (u16) (M2C_FIELD(temp, u16 *, 0x10) | (M2C_FIELD(state, u16 *, 0xC) & 4));
        M2C_FIELD(state, s32 *, 0x8) = library_value(&state, &active);
        M2C_FIELD(state, M2C_UNK **, 0) = &advance;
    }
}
"""


def test_nested_sdk_forward_requires_project_evidence(monkeypatch):
    sdk_address = 0x80001000
    sdk_target = bytes(8)
    sdk_proof = {'kind': 'sdk', 'name': 'library_value', 'verified': True,
                 'verification_method': 'sdk-signature',
                 'target_sha256': hashlib.sha256(sdk_target).hexdigest()}
    sdk = {'name': 'library_value', 'vram': sdk_address, 'status': 'asm',
           'size': len(sdk_target), 'target': sdk_target, 'meta': json.dumps({'verified_assembly': sdk_proof})}
    callback = {'name': 'advance', 'status': 'matched', 'matched_source': 'void advance(void) { }'}

    class Store:
        def all(self, sql, *args):
            assert args == (1, 'library_value', 'advance')
            return [sdk, callback]

    monkeypatch.setattr(sdk_functions, 'load_catalog', lambda _: {
        'library_value': sdk_functions.Entry('library_value', 'test', 'Returns a value.', zero_arguments=True),
    })
    monkeypatch.setattr(source_assembly, 'verified', lambda *args: False)
    caller = {'name': 'tick', 'asm': 'lui $t0, %hi(advance)', 'vram': 0x80000000,
              'target': struct.pack('>I', 0x0C000000 | ((sdk_address >> 2) & 0x03FFFFFF))}

    def facts():
        return '\n'.join(sdk_nested_forward.evidence(
            Store(), {'id': 1}, {}, SimpleNamespace(big_endian=True), caller, SOURCE,
        ))

    def repair(source=SOURCE, header='', callees=None):
        children = capture_followup_repairs.variants(source, 'tick', header, facts() if callees is None else callees)
        return dict(children).get(sdk_nested_forward.FAMILY)

    result = repair()
    assert 'void (*m0)(void);' in result
    assert 'RepairInner_tick *m4;' in result
    assert 'active = state->m4;' in result
    assert 'active->m10 = (u16) (active->m10 | (state->mC & 4));' in result
    assert 's32 library_value(void);' in result and 'state->m8 = library_value();' in result
    assert repair(callees='') is None
    assert repair(header='extern void *state;') is None
    assert repair(SOURCE.replace('active = temp;', 'active = temp; observe();')) is None
    assert repair(SOURCE.replace('state, u16 *, 0xC', 'state, u16 *, 0x8')) is None
    assert repair(SOURCE.replace('active = temp;', 'active = temp;\n        active = 0;')) is None
    assert repair(SOURCE.replace('#define M2C_CARRY 0', '#define M2C_CARRY 1')) is None

    caller['target'] = bytes(4)
    assert not facts()
    caller['target'] = struct.pack('>I', 0x0C000000 | ((sdk_address >> 2) & 0x03FFFFFF))
    callback['matched_source'] = 's32 advance(void) { return 0; }'
    assert not facts()
    callback['matched_source'] = 'void advance(void) { }'
    sdk['target'] = b'changed!'
    assert not facts()


def test_nested_formatter_checks_linked_literal_and_open_callback_contract(monkeypatch):
    from decompnet.app import sdk_nested_formatter as formatter

    source = M2C_MACROS + '''
s32 sprintf(void *, s32 *, u16, void **);
extern u8 *state;
extern void *active;
extern s32 advance;

void tick(void) {
    void *child;
    s8 *base;
    do {
        child = (*(s32 **)((s8 *)state + 0x8));
    } while (0);
    active = child;
    base = (s8 *)state;
    (*(u16 *)(base + 0x10)) = (u16) (*(u16 *)((s8 *)child + 0x8));
    sprintf(state + 0x12, "Item %d", (*(u16 *)((s8 *)state + 0x10)), &active);
    (*(u16 *)((s8 *)state + 0x30)) = (u16) (*(u16 *)((s8 *)active + 0xA));
    (*(s16 *)((s8 *)state + 0x32)) = -1;
    (*(s16 *)((s8 *)state + 0x34)) = (s16) ((*(s16 *)((s8 *)state + 0x32)) + 1);
    (*(s16 *)((s8 *)state + 0x36)) = -1;
    (*(s32 **)((s8 *)state + 0)) = &advance;
}
'''
    owner, child, literal, callback, sdk = (0x80002000, 0x80002004, 0x80003000, 0x80004000, 0x80005000)

    def address_pair(register, address):
        return [0x3C000000 | register << 16 | address >> 16,
                0x24000000 | register << 21 | register << 16 | (address & 0xFFFF)]

    def word(op, base, register, offset):
        return op << 26 | base << 21 | register << 16 | (offset & 0xFFFF)

    def relocation_pairs(*triples):
        return [[index * 4, kind, address]
                for high, low, address in triples for index, kind in ((high, 5), (low, 6))]

    def encode(words):
        return struct.pack(f'>{len(words)}I', *words)

    hi_fmt, lo_fmt = address_pair(5, literal)
    hi_cb, lo_cb = address_pair(14, callback)
    words = [
        *address_pair(3, owner), word(35, 3, 2, 0), word(9, 29, 29, -24), word(43, 29, 31, 20),
        word(35, 2, 14, 8), *address_pair(7, child), word(43, 7, 14, 0),
        word(37, 14, 24, 8), hi_fmt, word(41, 2, 24, 16), word(35, 3, 2, 0), lo_fmt,
        word(37, 2, 6, 16), 0x0C000000 | ((sdk >> 2) & 0x03FFFFFF), word(9, 2, 4, 18),
        address_pair(25, child)[0], word(35, 25, 25, child & 0xFFFF), *address_pair(3, owner),
        word(35, 3, 9, 0), word(37, 25, 8, 10), word(9, 0, 4, -1), word(41, 9, 8, 48),
        word(35, 3, 10, 0), hi_cb, word(41, 10, 4, 50), word(35, 3, 2, 0), lo_cb,
        word(33, 2, 11, 50), 0, word(9, 11, 12, 1), word(41, 2, 12, 52),
        word(35, 3, 13, 0), 0, word(41, 13, 4, 54), word(35, 3, 15, 0), 0,
        word(43, 15, 14, 0), word(35, 29, 31, 20), word(9, 29, 29, 24), 0x03E00008, 0,
    ]
    relocs = relocation_pairs(
        (0, 1, owner), (6, 7, child), (10, 13, literal), (17, 18, child), (19, 20, owner), (26, 29, callback),
    ) + [[60, 4, sdk]]
    caller = {'name': 'tick', 'vram': 0x80001000, 'asm': 'jal sprintf',
              'target': encode(words), 'relocs': json.dumps(relocs)}
    sdk_proof = {'kind': 'sdk', 'name': 'sprintf', 'verified': True, 'verification_method': 'sdk-signature',
                 'target_sha256': hashlib.sha256(b'libc').hexdigest()}
    library = {'name': 'sprintf', 'vram': sdk, 'status': 'asm', 'size': 4, 'target': b'libc',
               'meta': json.dumps({'verified_assembly': sdk_proof})}
    target = {
        'name': 'advance', 'vram': callback, 'status': 'open', 'matched_source': None,
        'best_source': 'void advance(void) { }',
        'target': encode([*address_pair(2, owner), 0x03E00008, 0]),
        'asm': ('/* 0 80004000 3C028000 */ lui $v0, %hi(state)\n'
                '/* 4 80004004 24422000 */ addiu $v0, $v0, %lo(state)\n'
                '/* 8 80004008 03E00008 */ jr $ra\n'
                '/* C 8000400C 00000000 */ nop'),
        'relocs': json.dumps(relocation_pairs((0, 1, owner))),
    }
    sibling = {'matched_source': 'void sibling(void) { *(void (**)(void))state = later; }',
               'relocs': target['relocs']}

    class Store:
        def all(self, sql, *args):
            return [library, target] if 'vram IN' in sql else [sibling]

    class Net:
        format = b'Item %d\0'

        def reader(self, proj, fn):
            return lambda address, length: self.format[:length] if address == literal else None

        def symbols(self, project):
            return SimpleNamespace(resolve={'state': owner, 'active': child}.get)

        def _asm_text(self, row, proj):
            return row['asm']

    monkeypatch.setattr(source_assembly, 'verified', lambda *args: False)
    net = Net()
    console = SimpleNamespace(big_endian=True)

    def facts(text=source):
        return '\n'.join(sdk_nested_forward.evidence(Store(), {'id': 1}, {}, console, caller, text, net))

    def repair(text=source, header=''):
        return dict(capture_followup_repairs.variants(text, 'tick', header, facts(text))).get(sdk_nested_forward.FAMILY)

    result = repair()
    assert result and 'sprintf(state->m12, "Item %d", state->m10);' in result
    assert 'char m12[11];' in result and 'void (*m0)(void);' in result
    assert 'active = state->m8;' in result and 'state->m30 = active->mA;' in result
    assert sdk_nested_forward.without_facts(facts()) == ''
    changed_literal = source.replace('Item %d', 'Name %d')
    assert not capture_followup_repairs.variants(changed_literal, 'tick', callees=facts())
    assert not repair(header='extern u8 *state;')
    assert not repair(source.replace('Item %d', 'Item %*d'))
    assert not repair(source.replace('Item %d', 'Item %d %d'))
    assert not repair(source.replace('state + 0x12', 'state + 0x2A'))
    assert formatter._literal_size('Duty %% %d') == 13

    net.format = b'Item %u\0'
    assert not repair()
    net.format = b'Item %d\0'
    library['target'] = b'fake'
    assert not repair()
    library['target'] = b'libc'
    caller['relocs'] = json.dumps(relocs[:-1] + [[60, 4, sdk + 4]])
    assert not repair()
    caller['relocs'] = json.dumps(relocs)
    caller['target'] = encode(words[:14] + [word(33, 2, 6, 16)] + words[15:])
    assert not repair()
    caller['target'] = encode(words)
    target['best_source'] = 's32 advance(void) { return 0; }'
    assert not repair()
    target['best_source'] = 'void advance(void) { }'
    bad_caller = ('/* 0 80006000 0C001000 */ jal advance\n'
                  '/* 4 80006004 00000000 */ nop\n'
                  '/* 8 80006008 00402025 */ or $a0, $v0, $zero')
    with monkeypatch.context() as patch:
        patch.setattr(formatter.return_contract_evidence, '_callers', lambda *args: [('caller', bad_caller)])
        assert not repair()
    sibling['matched_source'] = 'void sibling(void) { *(s32 (**)(s32))state = later; }'
    assert not repair()
