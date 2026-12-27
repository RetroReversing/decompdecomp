"""Resolve a relocated callback in a bounded MIPS countdown handoff."""

import json
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import _mips_uses, fields
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_HI16, R_MIPS_LO16

FAMILY = 'matched_callback_store'
_HEX = r'0x[0-9a-fA-F]+'
_FACT = re.compile(rf'^/\* decompdecomp MIPS callback store: ({IDENT}) ({IDENT}) ({IDENT}) \*/$', re.M)
_SOURCE = re.compile(
    rf'\{{\s*void \*(?P<temp>{IDENT});\s*'
    rf'(?P<timer>M2C_FIELD\((?P<owner>{IDENT}), s32 \*, (?P<timer_off>{_HEX})\)) = '
    rf'\(s32\) \((?P=timer) - 1\);\s*'
    rf'if \((?P=timer) < 0\) \{{\s*'
    rf'(?P=temp) = (?P<child>M2C_FIELD\(M2C_FIELD\((?P=owner), void \*\*, (?P<outer_off>{_HEX})\), '
    rf'void \*\*, (?P<inner_off>{_HEX})\));\s*'
    rf'(?P<publish>{IDENT}) = (?P=temp);\s*'
    rf'(?P<flags>M2C_FIELD\((?P=temp), u8 \*, (?P<flags_off>{_HEX})\)) = '
    rf'\(u8\) \((?P=flags) \| (?P<mask>M2C_FIELD\((?P=owner), u16 \*, (?P<mask_off>{_HEX})\))\);\s*'
    rf'(?P<wrong>M2C_FIELD\((?P=owner), M2C_UNK \*\*, 0\) = &\(\*\(M2C_UNK \*\) &(?P=publish)\);)\s*'
    rf'\}}\s*\}}',
)


def without_markers(source):
    return _FACT.sub('', source)


def _offset(word):
    return (word & 0x7FFF) - (word & 0x8000)


def _link_pair(words, relocs, high, low):
    upper, lower = words[high], words[low]
    reg = (upper >> 16) & 31
    address = relocs.get((high * 4, R_MIPS_HI16))
    if (upper >> 26 != 15 or not reg or lower >> 16 != (0x2400 | (reg << 5) | reg)
            or address is None or relocs.get((low * 4, R_MIPS_LO16)) != address
            or (((upper & 0xFFFF) << 16) + _offset(lower)) & 0xFFFFFFFF != address):
        return None
    if not _unchanged(words[high + 1:low], reg):
        return None
    return reg, address


def _word(op, base, register, offset):
    return (op << 26) | (base << 21) | (register << 16) | (offset & 0xFFFF)


def _unchanged(words, reg):
    return all((uses := _mips_uses(word)) is not None and reg not in uses[1] for word in words)


def _linked_store(code, relocations, site, big_endian):
    if len(code) != 29 * 4:
        return None
    words = words_of(code, big_endian)
    relocations = json.loads(relocations or '[]')
    relocs = {(offset, method): address for offset, method, address in relocations}
    if len(relocs) != len(relocations):
        return None
    owner = _link_pair(words, relocs, 0, 1)
    published = _link_pair(words, relocs, 15, 17)
    callback = _link_pair(words, relocs, 21, 25)
    if not owner or not published or not callback or len({owner[1], published[1], callback[1]}) != 3:
        return None
    root, shared, value = owner[0], published[0], callback[0]

    def dest(i):
        return (words[i] >> 16) & 31

    obj, count, reduced, test = (dest(i) for i in (2, 4, 6, 10))
    first, child, mask, flags, final = (dest(i) for i in (14, 16, 19, 20, 24))
    _, source, other, joined, operation = fields(words[22])
    timer, outer, inner, mask_off, flags_off = (
        int(site[key], 0) for key in ('timer_off', 'outer_off', 'inner_off', 'mask_off', 'flags_off')
    )
    if any(offset > 0x7FFF for offset in (timer, outer, inner, mask_off, flags_off)):
        return None
    expected = {
        2: _word(35, root, obj, 0), 3: 0, 4: _word(35, obj, count, timer), 5: 0,
        6: _word(9, count, reduced, -1), 7: _word(43, obj, reduced, timer),
        8: _word(35, root, obj, 0), 9: 0, 10: _word(35, obj, test, timer), 11: 0,
        12: _word(1, test, 1, 14), 13: 0, 14: _word(35, obj, first, outer),
        16: _word(35, first, child, inner), 18: _word(43, shared, child, 0),
        19: _word(37, obj, mask, mask_off), 20: _word(36, child, flags, flags_off),
        23: _word(40, child, joined, flags_off), 24: _word(35, root, final, 0),
        26: _word(43, final, value, 0), 27: JR_RA, 28: 0,
    }
    if (any(words[i] != word for i, word in expected.items()) or words[22] >> 26 or operation != 37
            or {source, other} != {mask, flags} or mask == flags
            or not all((root, obj, count, reduced, test, first, child, mask, flags, joined, final))
            or not _unchanged(words[2:24], root)
            or not _unchanged(words[4:7], obj) or not _unchanged(words[9:19], obj)
            or not _unchanged(words[15:16], first) or not _unchanged(words[17:23], child)
            or not _unchanged(words[20:22], mask) or not _unchanged(words[21:22], flags)
            or final == value):
        return None
    return owner[1], published[1], callback[1]


def evidence(net, proj, fn, source):
    fn = dict(fn)
    if (fn.get('n_insns') != 29 or not fn.get('target') or not hasattr(net, 'symbols')
            or 'big_endian' not in dict(proj)):
        return []
    span = find(source, fn['name'])
    clean = _blank(source)
    opening = clean.find('{', span[0], span[1]) if span else -1
    site = _SOURCE.fullmatch(clean[opening:span[1]].rstrip()) if opening >= 0 else None
    if not site:
        return []
    proof = _linked_store(fn['target'], fn.get('relocs'), site, bool(proj['big_endian']))
    if not proof:
        return []
    owner, published, address = proof
    symbols = net.symbols(proj['id'])
    if symbols.resolve(site['owner']) != owner or symbols.resolve(site['publish']) != published:
        return []
    rows = net.project_store(proj['id']).all(
        'SELECT name, status, matched_source FROM functions WHERE project_id=? AND vram=? AND gone_mark IS NULL LIMIT 2',
        proj['id'], address,
    )
    if len(rows) != 1 or rows[0]['status'] != 'matched':
        return []
    row = rows[0]
    callee = row['name']
    if callee == fn['name'] or not re.fullmatch(IDENT, callee):
        return []
    matched = _blank(row['matched_source'] or '')
    definition = find(matched, callee)
    if not definition or not re.match(rf'\s*void\s+{callee}\s*\(\s*void\s*\)\s*{{', matched[definition[0]:definition[1]]):
        return []
    return [f"/* decompdecomp MIPS callback store: {site['owner']} {site['publish']} {callee} */"]


def variants(source, name, header, callees, part):
    facts = set(_FACT.findall(callees))
    if not facts:
        return []
    site = _SOURCE.fullmatch(part.clean[part.opening:part.end].rstrip())
    if not site:
        return []
    owner, published = site['owner'], site['publish']
    callbacks = [callback for root, slot, callback in facts if (root, slot) == (owner, published)]
    if len(callbacks) != 1 or owner == published:
        return []
    callback = callbacks[0]
    if re.search(rf'\b{callback}\b', part.clean + _blank(header)):
        return []
    start, _ = find(source, name)
    if any(not re.search(rf'^\s*extern\s+void\s*\*\s*{symbol}\s*;', part.clean[:start], re.M)
           for symbol in (owner, published)):
        return []
    if re.search(r'/[/*]', source[part.opening:part.end]):
        return []
    declaration = (start, start, f'extern void {callback}(void);\n\n')
    lvalue = f'*(void (**)(void)){owner} = {callback};'
    simple = edit(source, [declaration, (part.opening + site.start('wrong'), part.opening + site.end('wrong'), lvalue)])
    body = (f'{{\n    {site["timer"]} -= 1;\n'
            f'    if ({site["timer"]} < 0) {{\n'
            f'        {published} = {site["child"]};\n'
            f'        M2C_FIELD({published}, u8 *, {site["flags_off"]}) |= {site["mask"]};\n'
            f'        {lvalue}\n    }}\n}}')
    return [(FAMILY, edit(source, [declaration, (part.opening, part.opening + site.end(), body)])), (FAMILY, simple)]
