"""Recover an o32 byte-valued selector from the linked callers and its bit uses."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..project import compiler_for
from ..rom.match import R_MIPS_26
from .callback_symbol_evidence import _word
from .linked_two_double_outputs import _calls
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_packed_selector'
_FACT = re.compile(r'^/\* decompdecomp packed selector: ([0-9a-f]{64}) \*/$', re.M)
_TYPES = ('RepairVector', 'RepairVectorTable', 'RepairPackedSelector', 'RepairPackedSelectorSize')


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    clean = _blank(source)
    span = find(source, name)
    if not span or clean[:span[0]].strip() or clean[span[1]:].strip():
        return None
    signature = (
        rf'void {re.escape(name)}\(void \*(?P<table>{IDENT}), u32 (?P<selector>{IDENT}), '
        rf'f32 \*(?P<x>{IDENT}), f32 \*(?P<y>{IDENT}), f32 \*(?P<z>{IDENT})\)\s*\{{\s*'
        rf'u8 \*(?P<byte>{IDENT}) = \(u8 \*\)&(?P=selector);\s*'
    )
    body = ''.join(
        rf'\*(?P={name}) = \*\(f32 \*\)\(\*\(u8 \*\*\)\(\(u8 \*\)(?P=table) \+ 4\) '
        rf'\+ \(\(?(?P=byte)\[0\] & 15\)\)? \* 12{offset}\);\s*'
        rf'if \(\(?(?P=selector) & {flag}\)\)? \*(?P={name}) = 0\.0f - \*(?P={name});\s*'
        for name, offset, flag in (('x', '', '0x40000000'), ('y', r' \+ 4', '0x20000000'), ('z', r' \+ 8', '0x10000000'))
    )
    hit = re.fullmatch(signature + body + r'\}', clean[slice(*span)].strip())
    if not hit or len({name, *hit.groups()}) != 7:
        return None
    return hit.groupdict()


def _rt(word):
    return (word >> 16) & 31


def _rd(word):
    return (word >> 11) & 31


def _special(op, left=0, right=0, dest=0, shift=0):
    return (left << 21) | (right << 16) | (dest << 11) | (shift << 6) | op


def _read_component(words, layout, input_byte, target, offset):
    mask, scale, base, product, indexed, fetch, store = layout
    row = _rt(words[mask])
    lo, table, address, value = _rd(words[product]), _rt(words[base]), _rd(words[indexed]), _rt(words[fetch])
    return (
        words[mask] == _word(0xC, input_byte, row, 15)
        and words[scale] == _special(0x19, row, 3)
        and words[base] == _word(0x23, 4, table, 4)
        and words[product] == _special(0x12, dest=lo)
        and words[indexed] == _special(0x21, table, lo, address)
        and words[fetch] == _word(0x31, address, value, offset)
        and words[store] == _word(0x39, target, value, 0)
    )


def _flag(words, layout, target, shift):
    reread, sign, branch, fetch, negate, store, join = layout
    arg, tested = _rt(words[reread]), _rd(words[sign])
    value = _rt(words[fetch])
    result = (words[negate] >> 6) & 31
    return (
        words[reread] == _word(0x23, 29, arg, 4)
        and words[sign] == _special(0, right=arg, dest=tested, shift=shift)
        and words[branch] == _word(1, tested, 1, join - branch - 1)
        and words[fetch] == _word(0x31, target, value, 0)
        and words[negate] == _word(0x11, 0x10, value, (result << 6) | 1)
        and words[store] == _word(0x39, target, result, 0)
    )


def _selector_reader(fn):
    words = words_of(fn['target'] or b'', True)
    if len(words) != 61 or _relocations(fn):
        return False
    checks = {
        0: _word(0x2B, 29, 5, 4),
        1: _word(0x24, 29, _rt(words[1]), 4),
        2: _word(9, 0, 3, 12),
        15: _word(0x24, 29, _rt(words[15]), 4),
        16: _word(0x11, 4, 0, 0),
        21: words[15],
        25: _word(0x11, 4, 0, 0),
        35: _word(0x24, 29, _rt(words[35]), 4),
        40: words[35],
        44: _word(0x23, 29, 2, 0x10),
        59: _special(8, left=31),
    }
    nops = (9, 12, 18, 29, 32, 37, 48, 51, 54, 56, 60)
    reads = ((3, 4, 5, 6, 7, 8, 10), (23, 24, 22, 26, 27, 28, 30), (42, 43, 41, 45, 46, 47, 49))
    flags = ((11, 13, 14, 17, 19, 20, 22), (31, 33, 34, 36, 38, 39, 41), (50, 52, 53, 55, 57, 58, 59))
    return (
        all(words[index] == expected for index, expected in checks.items())
        and all(words[index] == 0 for index in nops)
        and all(_read_component(words, layout, _rt(words[byte]), dest, offset)
                for layout, byte, dest, offset in zip(reads, (1, 15, 35), (6, 7, 2), (0, 4, 8), strict=True))
        and all(_flag(words, layout, dest, shift)
                for layout, dest, shift in zip(flags, (6, 7, 2), (1, 2, 3), strict=True))
    )


def _byte_call(row, target):
    refs = [(offset, kind) for (offset, kind), value in _relocations(row).items() if value == target]
    if not refs or any(kind != R_MIPS_26 for _, kind in refs):
        return False
    calls = _calls(row, target)
    if not calls or {offset for offset, _ in refs} != {4 * index for index in calls}:
        return False
    words = words_of(row['target'] or b'', True)
    for index in calls:
        if index < 9 or index + 1 >= len(words):
            return False
        load, step_one, step_two, step_three, push, fetch, save, extra, third = words[index - 9:index]
        byte = _rt(load)
        # The caller loads one byte, puts it at the big-endian head of the
        # argument home, and loads that home into a1 before the call.
        if (load >> 26 != 0x24 or not byte or push != _word(0x28, 29, byte, 4)
                or fetch != _word(0x23, 29, 5, 4)
                or step_one >> 26 != 0x23 or step_two >> 26 != 9 or step_three >> 26 != 0x23
                or byte in (_rt(step_one), _rt(step_two), _rt(step_three))
                or save >> 16 != _word(0x2B, 29, 4, 0) >> 16
                or extra >> 16 != _word(0x2B, 29, _rt(extra), 0x10) >> 16 or extra & 0xFFFF != 0x10
                or third >> 16 != _word(9, 29, 7, 0) >> 16
                or words[index + 1] >> 26 != 0x2B):
            return False
    return True


def evidence(store, proj, cfg, console, fn, source):
    if not console.big_endian or not _site(source, fn['name']):
        return []
    # IDO 5.3 puts these one-byte bitfields in declaration order, high bit first.
    if compiler_for(cfg, fn['vram'], fn).get('toolchain') != 'ido-5.3' or not _selector_reader(fn):
        return []
    callers = store.all(
        'SELECT vram,target,relocs FROM functions WHERE project_id=? AND gone_mark IS NULL '
        'AND relocs LIKE ? LIMIT 9', proj['id'], f'%{fn["vram"]}]%',
    )
    if not 2 <= len(callers) <= 8 or len({row['vram'] for row in callers}) != len(callers):
        return []
    if not all(_byte_call(row, fn['vram']) for row in callers):
        return []
    return [f'/* decompdecomp packed selector: {hashlib.sha256(source.encode()).hexdigest()} */']


def selector_declaration():
    """The IDO packed byte type shared by the decoder and its callers."""
    _, _, packed, size = _TYPES
    return f"""typedef struct {{
    unsigned char unused : 1;
    unsigned char negate_x : 1;
    unsigned char negate_y : 1;
    unsigned char negate_z : 1;
    unsigned char index : 4;
}} {packed};
typedef char {size}[(sizeof({packed}) == 1) ? 1 : -1];"""


def variants(source, name, header, callees):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    site = _site(source, name)
    if not site or name in _TYPES or set(_TYPES).intersection(re.findall(IDENT, _blank(header))):
        return []
    vector, table, packed, _ = _TYPES
    child = f"""typedef struct {{ f32 x, y, z; }} {vector};
typedef struct {{ u8 pad[4]; const {vector} *vectors; }} {table};
{selector_declaration()}

void {name}({table} *{site['table']}, {packed} {site['selector']}, f32 *{site['x']}, f32 *{site['y']}, f32 *{site['z']}) {{
"""
    for component in ('x', 'y', 'z'):
        out = site[component]
        child += (f"    *{out} = {site['table']}->vectors[{site['selector']}.index].{component};\n"
                  f"    if ({site['selector']}.negate_{component} != 0) {{\n"
                  f"        *{out} = 0.0f - *{out};\n"
                  "    }\n")
    return [(FAMILY, child + '}\n')]
