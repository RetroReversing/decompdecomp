"""Pass a scene payload's initialized selector byte to its matched decoder."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..project import compiler_for
from .callback_symbol_evidence import _link_pair, _word
from .linked_packed_selector import _TYPES, _byte_call, _rd, _rt, _selector_reader, _special, selector_declaration
from .linked_two_double_outputs import _calls
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_packed_selector_call'
_FACT = re.compile(r'^/\* decompdecomp packed selector call: ([a-f0-9]{64}) \*/$', re.M)
_SITE = re.compile(
    rf'^\{{\s*(?P<dead>s32 (?P<arg>{IDENT});\s*)'
    rf'(?P<byte>u8) (?P<selector>{IDENT});\s*void \*(?P<saved>{IDENT});\s*'
    rf'f32 (?P<x>{IDENT});\s*f32 (?P<y>{IDENT});\s*f32 (?P<z>{IDENT});\s*'
    rf'u8 \*(?P<dest>{IDENT});\s*u8 \*(?P<child>{IDENT});\s*u8 \*(?P<payload>{IDENT});\s*'
    rf'(?P=child) = \*\(u8 \*\*\)\((?P<owner>{IDENT}) \+ 0xC\);\s*(?P<published>{IDENT}) = (?P=child);\s*'
    r'(?P<load>(?P=selector) = \*\*\(u8 \*\*\)\((?P=payload) \+ 0x44\);)\s*'
    r'(?P=dest) = (?P=owner) \+ 0x120;\s*(?P<setup>(?P=payload) = (?P=child) \+ 0x120;\s*)'
    rf'\*\(s32 \*\)\((?P=dest) \+ 4\) = \(s32\)&(?P<table>{IDENT});\s*'
    r'\*\(u8 \*\)\((?P=payload) \+ 0x6A\) = \*\(u8 \*\)\((?P=payload) \+ 0x6A\) \+ 1;\s*'
    r'(?P=saved) = (?P=dest);\s*(?P=published) = \*\(u8 \*\*\)\(\*\(u8 \*\*\)\((?P=owner) \+ 0xC\) \+ 0xC\);\s*'
    rf'(?P<shift>(?P=arg) = \(u32\)(?P=selector) << 24;\s*)(?P<callee>{IDENT})\('
    r'(?P=dest), (?P=selector), &(?P=x), &(?P=y), &(?P=z)\);',
)
_INDEXED = re.compile(
    rf'^\{{\s*(?P<dead>u8 (?P<arg>{IDENT});\s*)'
    rf'f32 (?P<x>{IDENT});\s*f32 (?P<y>{IDENT});\s*f32 (?P<z>{IDENT});\s*'
    rf'u8 {IDENT}\[0x44\];\s*u8 {IDENT}\[0x40\];\s*u8 {IDENT}\[0x40\];\s*'
    rf'(?P<byte>u8) (?P<selector>{IDENT});\s*void \*(?P<saved>{IDENT});\s*'
    rf'void \*(?P<dest>{IDENT});\s*u8 \*(?P<child>{IDENT});\s*void \*(?P<payload>{IDENT});\s*'
    rf'(?P=child) = M2C_FIELD\((?P<owner>{IDENT}), M2C_UNK \*\*, 0xC\);\s*(?P<published>{IDENT}) = (?P=child);\s*'
    r'(?P=payload) = (?P=child) \+ 0x120;\s*(?P=dest) = (?P=owner) \+ 0x120;\s*'
    r'(?P<indexed>(?P=selector) = \*\(s32 \*\)\(M2C_FIELD\((?P=payload), s32 \*, 0x40\) '
    r'\+ M2C_FIELD\((?P=payload), u8 \*, 0x6B\)\);)\s*'
    rf'M2C_FIELD\((?P=dest), M2C_UNK \*\*, 4\) = &(?P<table>{IDENT});\s*'
    r'M2C_FIELD\((?P=payload), u8 \*, 0x6B\) = \(u8\) \(M2C_FIELD\((?P=payload), u8 \*, 0x6B\) \+ 1\);\s*'
    r'(?P=saved) = (?P=dest);\s*'
    r'(?P=published) = M2C_FIELD\(M2C_FIELD\((?P=owner), M2C_UNK \*\*, 0xC\), M2C_UNK \*\*, (?P<offset>0x4)\);\s*'
    rf'(?P<callee>{IDENT})\((?P=dest), (?P<arg_use>(?P=arg)), &(?P=x), &(?P=y), &(?P=z)\);',
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    site = _SITE.match(clean[opening:span[1]]) or _INDEXED.match(clean[opening:span[1]])
    if not site:
        return None
    indexed = 'indexed' in site.groupdict()
    counts = (('arg', 2), ('selector', 2 if indexed else 4), ('payload', 6 if indexed else 5), ('callee', 2))
    if any(len(re.findall(rf'\b{site[key]}\b', clean)) != count for key, count in counts):
        return None
    roles = ('arg', 'selector', 'x', 'y', 'z', 'saved', 'dest', 'child', 'payload', 'owner', 'published', 'table', 'callee')
    if len({site[key] for key in roles}) != len(roles) or name in {site[key] for key in roles}:
        return None
    result = 'M2C_UNK' if indexed else 's32'
    prototype = re.search(rf'^{result} {site["callee"]}\(void \*, s32, f32 \*, f32 \*, f32 \*\);', clean[:span[0]], re.M)
    if not prototype:
        return None
    return site, opening, prototype


def _native(fn, callee):
    if _calls(fn, callee) != [32] or not _byte_call(fn, callee):
        return None
    words = words_of(fn['target'] or b'', True)
    relocs = _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    published = _link_pair(words, relocs, 6, 7)
    table = _link_pair(words, relocs, 13, 14)
    if not all((owner, published, table)):
        return None
    child = _rt(words[5])
    root = _rt(words[2])
    const = _rt(words[10])
    local = _rt(words[11])
    copied = _rt(words[12])
    reloaded, next_child, next_payload, grandchild = (_rt(words[i]) for i in (22, 24, 25, 26))
    # Read the payload through the child pointer that was just published.
    checks = {
        2: _word(0x23, owner[0], root, 0),
        3: _word(9, 29, 29, -0x50),
        4: _word(0x2B, 29, 31, 0x2C),
        5: _word(0x23, root, child, 0xC),
        8: _word(0x2B, published[0], child, 0),
        9: _word(9, child, 2, 0x120),
        10: _word(0x23, 2, const, 0x44),
        11: _word(9, 29, local, 0x4C),
        12: _word(0x24, const, copied, 0),
        15: _word(9, root, 4, 0x120),
        16: _word(0x28, local, copied, 0),
        17: _word(0x2B, 4, table[0], 4),
        18: _word(0x24, 2, 12, 0x6A),
        19: _word(9, 29, 6, 0x40),
        20: _word(9, 12, 13, 1),
        21: _word(0x28, 2, 13, 0x6A),
        22: _word(0x23, owner[0], reloaded, 0),
        23: _word(0x24, local, copied, 0),
        24: _word(0x23, reloaded, next_child, 0xC),
        25: _word(9, 29, next_payload, 0x38),
        26: _word(0x23, next_child, grandchild, 0xC),
        29: _word(0x2B, 29, 4, 0x44),
        30: _word(0x2B, 29, next_payload, 0x10),
        31: _word(9, 29, 7, 0x3C),
        33: _word(0x2B, published[0], grandchild, 0),
    }
    if any(words[index] != expected for index, expected in checks.items()):
        return None
    links = (owner[1], published[1], table[1])
    return links if len(set(links)) == 3 else None


def _native_indexed(fn, callee):
    if _calls(fn, callee) != [35] or not _byte_call(fn, callee):
        return None
    words, relocs = words_of(fn['target'] or b'', True), _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    published = _link_pair(words, relocs, 7, 8)
    table = _link_pair(words, relocs, 16, 17)
    if not all((owner, published, table)):
        return None
    root, child, selectors, index, local = (_rt(words[i]) for i in (3, 6, 11, 12, 13))
    indexed, byte = _rd(words[14]), _rt(words[15])
    step, stepped, out_z = (_rt(words[i]) for i in (21, 23, 22))
    reloaded, next_child, grandchild = (_rt(words[i]) for i in (25, 27, 29))
    checks = {
        2: _word(9, 29, 29, -0x118),
        3: _word(0x23, owner[0], root, 0),
        4: _word(0x2B, 29, 31, 0x34),
        5: _word(0x2B, 29, 16, 0x30),
        6: _word(0x23, root, child, 0xC),
        9: _word(0x2B, published[0], child, 0),
        10: _word(9, child, 2, 0x120),
        11: _word(0x23, 2, selectors, 0x40),
        12: _word(0x24, 2, index, 0x6B),
        13: _word(9, 29, local, 0x44),
        14: _special(0x21, selectors, index, indexed),
        15: _word(0x24, indexed, byte, 0),
        18: _word(9, root, 4, 0x120),
        19: _word(0x28, local, byte, 0),
        20: _word(0x2B, 4, table[0], 4),
        21: _word(0x24, 2, step, 0x6B),
        22: _word(9, 29, out_z, 0x10C),
        23: _word(9, step, stepped, 1),
        24: _word(0x28, 2, stepped, 0x6B),
        25: _word(0x23, owner[0], reloaded, 0),
        26: _word(0x24, local, byte, 0),
        27: _word(0x23, reloaded, next_child, 0xC),
        28: _word(9, 29, 6, 0x114),
        29: _word(0x23, next_child, grandchild, 0xC),
        32: _word(0x2B, 29, 4, 0x3C),
        33: _word(0x2B, 29, out_z, 0x10),
        34: _word(9, 29, 7, 0x110),
        36: _word(0x2B, published[0], grandchild, 0),
    }
    links = owner[1], published[1], table[1]
    if any(words[index] != expected for index, expected in checks.items()) or len(set(links)) != 3:
        return None
    return links


def evidence(net, store, proj, cfg, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (found := _site(source, fn['name'])):
        return []
    if compiler_for(cfg, fn['vram'], fn).get('toolchain') != 'ido-5.3':
        return []
    site, _, _ = found
    rows = store.all(
        "SELECT name,vram,target,relocs FROM functions WHERE project_id=? AND status='matched' "
        'AND gone_mark IS NULL AND name=? LIMIT 2',
        proj['id'], site['callee'],
    )
    if len(rows) != 1 or not _selector_reader(rows[0]):
        return []
    witness = _native_indexed if 'indexed' in site.groupdict() else _native
    addresses = witness(fn, rows[0]['vram'])
    symbols = net.symbols(proj['id'])
    if addresses != tuple(symbols.resolve(site[key]) for key in ('owner', 'published', 'table')):
        return []
    return [f'/* decompdecomp packed selector call: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header, callees):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (found := _site(source, name)):
        return []
    site, opening, prototype = found
    _, _, packed, size = _TYPES
    if {packed, size}.intersection(re.findall(IDENT, _blank(source))):
        return []
    if {packed, size, site['callee']}.intersection(re.findall(IDENT, _blank(header))):
        return []
    body = [
        (opening + site.start('dead'), opening + site.end('dead'), ''),
        (opening + site.start('byte'), opening + site.end('byte'), packed),
    ]
    if 'indexed' in site.groupdict():
        payload = site['payload']
        selected = (f'{site["selector"]} = ((const {packed} *)M2C_FIELD({payload}, void **, 0x40))'
                    f'[M2C_FIELD({payload}, u8 *, 0x6B)];')
        body.extend([
            (opening + site.start('indexed'), opening + site.end('indexed'), selected),
            (opening + site.start('offset'), opening + site.end('offset'), '0xC'),
            (opening + site.start('arg_use'), opening + site.end('arg_use'), site['selector']),
        ])
    else:
        lhs, rhs = (opening + site.start('load'), opening + site.end('load'))
        start, end = (opening + site.start('setup'), opening + site.end('setup'))
        indent = source[source.rfind('\n', 0, lhs) + 1:lhs]
        body.extend([
            (lhs, rhs, f'{site["payload"]} = {site["child"]} + 0x120;\n{indent}'
                       f'{site["selector"]} = **(const {packed} **)({site["payload"]} + 0x44);'),
            (start, end, ''),
            (opening + site.start('shift'), opening + site.end('shift'), ''),
        ])
    declaration = f'{selector_declaration()}\nvoid {site["callee"]}(void *, {packed}, f32 *, f32 *, f32 *);'
    return [(FAMILY, edit(source, [(*prototype.span(), declaration), *body]))]
