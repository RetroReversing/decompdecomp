import hashlib

from decompnet.app import capture_followup_repairs, sdk_fixed_transform

_SOURCE = """void translate(u8 *dest, u8 *src, f32 x, f32 y, s32 z) {
    f32 sp34;
    f32 sp30;
    f32 sp2C;
    guMtxXFML(src + 0x88, x, y, M2C_BITWISE(f32, z), &sp34, &sp30, &sp2C);
    M2C_FIELD(dest, f64 *, 0x40) = M2C_FIELD(src, f64 *, 0x40) + (f64) sp34;
}
"""


def _facts(source):
    digest = hashlib.sha256(source.encode()).hexdigest()
    return f'/* decompdecomp SDK fixed transform: {digest} */'


def test_sdk_fixed_transform_variant_preserves_source_scope():
    facts = _facts(_SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'translate', callees=facts)[0]
    assert family == sdk_fixed_transform.FAMILY
    assert 'void translate(u8 *dest, u8 *src, f32 x, f32 y, f32 z)' in child
    assert 'void guMtxXFML(RepairFixedTransform *, f32, f32, f32, f32 *, f32 *, f32 *);' in child
    assert 'guMtxXFML((RepairFixedTransform *)(src + 0x88), x, y, z, &sp34, &sp30, &sp2C);' in child
    assert _SOURCE.splitlines()[-2] in child
    assert not capture_followup_repairs._strip_evidence_markers(facts)


def test_sdk_fixed_transform_requires_fresh_proof_and_unambiguous_source():
    facts = _facts(_SOURCE)
    emit = sdk_fixed_transform.variants
    assert not emit(_SOURCE, 'translate', '', '')
    assert not emit(_SOURCE + '\n', 'translate', '', facts)
    assert not emit(_SOURCE, 'translate', 'void guMtxXFML();', facts)
    reused = _SOURCE.replace('\n}', '\n    consume(z);\n}')
    assert not emit(reused, 'translate', '', _facts(reused))
    aliased = _SOURCE.replace('&sp2C);', '&sp30);')
    assert not emit(aliased, 'translate', '', _facts(aliased))
