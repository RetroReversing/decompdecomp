import hashlib
import json

from decompnet.app import forwarded_message_pointer as repair
from decompnet.rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16


def code(words):
    return b''.join(word.to_bytes(4, 'big') for word in words)


def call(address):
    return (3 << 26) | ((address & 0x0FFFFFFF) >> 2)


def link(hi, lo, symbol):
    return [(hi * 4, R_MIPS_HI16, symbol), (lo * 4, R_MIPS_LO16, symbol)]


def test_forwarded_message_pointer_checks_transparent_wrapper():
    sdk, queue = 0x80001400, 0x80003200
    words = [
        0x27BDFFE8, 0x00802825, 0xAFBF0014, 0x3C048000, 0x24843200,
        call(sdk), 0x24060001, 0x8FBF0014, 0x27BD0018, 0x03E00008, 0,
    ]
    row = dict(name='post_entry', status='matched', vram=0x80001000, target=code(words),
               relocs=json.dumps([*link(3, 4, queue), (20, R_MIPS_26, sdk)]),
               matched_source='void post_entry(s32 value) { osSendMesg(&events, value, 1); }')
    assert repair._wrapper_uses_message(row, sdk, queue, 'events')
    assert not repair._wrapper_uses_message(row, sdk, queue + 4, 'events')
    words[1] = 0x00803025  # The same value passed in the flag argument.
    assert not repair._wrapper_uses_message({**row, 'target': code(words)}, sdk, queue, 'events')
    discarded = 'void post_entry(s32 value) { osSendMesg(&events, 1, value); }'
    assert not repair._wrapper_uses_message({**row, 'matched_source': discarded}, sdk, queue, 'events')


def test_forwarded_message_pointer_requires_witnessed_array_address():
    wrapper, table = 0x80002000, 0x80006000
    words = [
        0x00044080, 0x01044021, 0x3C098000, 0x25296000,
        0x00084080, 0x01092821, 0x84A20010, call(wrapper), 0x00A02025,
    ]
    caller = dict(vram=0x80003000, target=code(words),
                  relocs=json.dumps([*link(2, 3, table), (28, R_MIPS_26, wrapper)]))
    assert repair._caller_passes_element(caller, wrapper, table)
    assert not repair._caller_passes_element(caller, wrapper, table + 8)
    changed = [*words[:6], 0x00002825, *words[7:]]
    assert not repair._caller_passes_element({**caller, 'target': code(changed)}, wrapper, table)

    source = """typedef struct Row {
    u8 *destination;
    u32 start;
    u32 length;
    u32 offset;
    s16 age;
} Row;
extern Row entries[];
void post_entry(s32);
void update(s32 index) {
    post_entry((s32)&entries[index]);
}
"""
    digest = hashlib.sha256(source.encode()).hexdigest()
    fact = f'/* decompdecomp forwarded message pointer: {digest} */'
    [(family, child)] = repair.variants(source, 'update', fact)
    assert family == repair.FAMILY
    assert 'void post_entry(void *);' in child
    assert 'post_entry(&entries[index]);' in child
    assert repair.variants(source + '\n', 'update', fact) == []
    assert repair._site(source.replace('entries[index]', 'entries[++index]'), 'update') is None
    assert repair._site(source.replace('u32 offset;', 'u64 offset;'), 'update') is None
