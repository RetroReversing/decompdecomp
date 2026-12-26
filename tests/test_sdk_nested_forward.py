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
