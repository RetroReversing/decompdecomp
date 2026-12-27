"""Pass a scene payload's initialized selector byte to its matched decoder."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..project import compiler_for
from .callback_symbol_evidence import _link_pair, _word
from .linked_packed_selector import _TYPES, _byte_call, _rt, _selector_reader, selector_declaration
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


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    site = _SITE.match(clean[opening:span[1]])
    if not site or any(len(re.findall(rf'\b{site[key]}\b', clean)) != count
                       for key, count in (('arg', 2), ('selector', 4), ('payload', 5), ('callee', 2))):
        return None
    roles = ('arg', 'selector', 'x', 'y', 'z', 'saved', 'dest', 'child', 'payload', 'owner', 'published', 'table', 'callee')
    if len({site[key] for key in roles}) != len(roles) or name in {site[key] for key in roles}:
        return None
    prototype = re.search(rf'^s32 {site["callee"]}\(void \*, s32, f32 \*, f32 \*, f32 \*\);', clean[:span[0]], re.M)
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
    addresses = _native(fn, rows[0]['vram'])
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
    lhs, rhs = (opening + site.start('load'), opening + site.end('load'))
    start, end = (opening + site.start('setup'), opening + site.end('setup'))
    indent = source[source.rfind('\n', 0, lhs) + 1:lhs]
    body = [
        (opening + site.start('dead'), opening + site.end('dead'), ''),
        (opening + site.start('byte'), opening + site.end('byte'), packed),
        (lhs, rhs, f'{site["payload"]} = {site["child"]} + 0x120;\n{indent}'
                   f'{site["selector"]} = **(const {packed} **)({site["payload"]} + 0x44);'),
        (start, end, ''),
        (opening + site.start('shift'), opening + site.end('shift'), ''),
    ]
    declaration = f'{selector_declaration()}\nvoid {site["callee"]}(void *, {packed}, f32 *, f32 *, f32 *);'
    return [(FAMILY, edit(source, [(*prototype.span(), declaration), *body]))]
