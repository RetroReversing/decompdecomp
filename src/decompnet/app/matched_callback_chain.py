"""Compose a matched callback's record layout with an unsigned chained store."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, view

from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26
from . import library_registry
from .callback_symbol_evidence import _offset, _word
from .sdk_nested_formatter import _relocations

FAMILY = 'matched_callback_halfword_chain'
_RULE = 'rule:clamped_count_chained_unsigned_halfword'
_FACT = re.compile(
    rf'^/\* decompdecomp callback halfword chain: ([0-9a-f]{{64}}) ({IDENT}) ({IDENT}) ({IDENT}) ([0-9]+) \*/$',
    re.M,
)
_SOURCE = re.compile(
    rf'\{{\s*u8 \*(?P<details>{IDENT});\s*'
    rf'(?P=details) = \(u8 \*\) (?P<owner>{IDENT});\s*(?P=details) \+= 0x120;\s*'
    rf'if \(\((?P<predicate>{IDENT})\(\)\) == 0\) \{{\s*return;\s*\}}\s*'
    rf'\*\(short \*\) \(\(char \*\) (?P=details) \+ (?P<index>0x[0-9A-Fa-f]{{1,2}})\) = (?P<value>[0-9]{{1,3}});\s*'
    rf'\*\(signed char \*\) \(\(char \*\) \(\*\(int \*\) \(\(char \*\) &(?P=owner) \+ 0x0\)\) \+ 0x85\) = (?P=value);\s*'
    rf'M2C_FIELD\((?P=owner), s32 \*, 0\) = &(?P<callback>{IDENT});\s*\}}',
)
_PRELUDE = '#define M2C_FIELD(e,t,o) (*(t)((s8 *)(e) + (o)))'
_DONOR = re.compile(
    rf'\btypedef struct\s*\{{\s*void\s*\(\s*\*(?P<callback>{IDENT})\)\(void\);\s*'
    rf'u8 {IDENT}\[0x81\];\s*u8 (?P<byte>{IDENT});\s*u8 {IDENT}\[0x9[Aa]\];\s*'
    rf's16 (?P<array>{IDENT})\[(?P<count>[1-9][0-9]?)\];\s*\}}\s*(?P<tag>{IDENT})\s*;',
)


def without_facts(source):
    return _FACT.sub('', source)


def _site(source, part):
    if not part:
        return None
    head = source[:part.opening]
    if head.count(_PRELUDE) != 1 or re.search(r'#|\b(?:volatile|restrict|asm|__asm__)\b',
                                            _blank(head.replace(_PRELUDE, ''))):
        return None
    hit = _SOURCE.fullmatch(source[part.opening:part.end].rstrip())
    if not hit or len({hit['owner'], hit['details'], hit['predicate'], hit['callback']}) != 4:
        return None
    byte_offset, value = int(hit['index'], 16), int(hit['value'])
    return hit if byte_offset % 2 == 0 and 0 <= value <= 255 else None


def _linked_site(fn, site, big_endian):
    code = dict(fn).get('target')
    if not code or len(code) != 23 * 4:
        return None
    words, relocs = words_of(code, big_endian), _relocations(fn)
    upper, lower = words[0] & 0xFFFF, _offset(words[1])
    owner = ((upper << 16) + lower) & 0xFFFFFFFF
    callback = (((words[14] & 0xFFFF) << 16) + _offset(words[17])) & 0xFFFFFFFF
    lw, sw, sh, sb, addiu = 35, 43, 41, 40, 9
    expected = {
        0: 0x3C030000 | upper, 1: _word(lw, 3, 3, lower), 2: _word(addiu, 29, 29, -32),
        3: _word(sw, 29, 31, 20), 4: _word(addiu, 3, 3, 0x120), 6: _word(sw, 29, 3, 28),
        7: _word(lw, 29, 3, 28), 8: 0x3C040000 | upper, 9: 0x10400009,
        10: _word(addiu, 4, 4, lower), 11: _word(addiu, 0, 15, int(site['value'])),
        12: _word(sh, 3, 15, int(site['index'], 16)), 13: _word(lw, 4, 24, 0),
        14: 0x3C190000 | (words[14] & 0xFFFF), 15: _word(sb, 24, 15, 0x85),
        16: _word(lw, 4, 8, 0), 17: _word(addiu, 25, 25, _offset(words[17])),
        18: _word(sw, 8, 25, 0), 19: _word(lw, 29, 31, 20), 20: _word(addiu, 29, 29, 32),
        21: JR_RA, 22: 0,
    }
    if any(words[i] != word for i, word in expected.items()):
        return None
    address = relocs.get((20, R_MIPS_26))
    if words[5] >> 26 != 3 or (((fn['vram'] + 24) & 0xF0000000) | ((words[5] & 0x03FFFFFF) << 2)) != address:
        return None
    return owner, address, callback


def _signature(source, name, result):
    span = find(source, name)
    return span if span and re.match(rf'\s*{result}\s+{name}\s*\(void\)\s*{{', source[slice(*span)]) else None


def _donor(source, site):
    matches = list(_DONOR.finditer(source))
    if len(matches) != 1:
        return None
    record = matches[0]
    owner = re.escape(site['owner'])
    if not re.search(rf'\bextern\s+{record["tag"]}\s*\*\s*{owner}\s*;', source):
        return None
    if (len({record['callback'], record['byte'], record['array']}) != 3
            or int(site['index'], 16) // 2 >= int(record['count'])):
        return None
    return record


def evidence(net, store, proj, console, fn, source):
    if '+= 0x120;' not in source or not hasattr(net, 'symbols'):
        return []
    part = view(source, fn['name'])
    site = _site(source, part)
    if not site:
        return []
    linked = _linked_site(fn, site, console.big_endian)
    if not linked:
        return []
    owner, predicate, callback = linked
    if net.symbols(proj['id']).resolve(site['owner']) != owner:
        return []
    rows = store.all(
        "SELECT name, vram, rom_offset, status, matched_source FROM functions "
        "WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?) LIMIT 3",
        proj['id'], predicate, callback,
    )
    targets = {row['vram']: row for row in rows}
    if len(rows) != 2 or set(targets) != {predicate, callback}:
        return []
    pred, donor = targets[predicate], targets[callback]
    caller_offset = dict(fn).get('rom_offset')
    if (pred['name'] != site['predicate'] or donor['name'] != site['callback']
            or pred['status'] != 'matched' or donor['status'] != 'matched'
            or donor['rom_offset'] is None or caller_offset is None
            or donor['rom_offset'] - callback != caller_offset - fn['vram']):
        return []
    pred_body, donor_body = (_blank(row['matched_source'] or '') for row in (pred, donor))
    if not _signature(pred_body, pred['name'], '(?:s32|int)') or not _signature(donor_body, donor['name'], 'void'):
        return []
    record = _donor(donor_body, site)
    if not record:
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    return [f'/* decompdecomp callback halfword chain: {digest} {record["callback"]} {record["byte"]} '
            f'{record["array"]} {record["count"]} */']


def variants(source, name, header='', callees='', asm=''):
    facts = _FACT.findall(callees)
    if not facts or not asm:
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    records = [(callback, byte, array, count) for key, callback, byte, array, count in facts if key == digest]
    if len(records) != 1:
        return []
    part = view(source, name)
    site = _site(source, part)
    if not site:
        return []
    owner, predicate, callback = (site[key] for key in ('owner', 'predicate', 'callback'))
    if 'details' in {owner, predicate, callback, name}:
        return []
    slot, byte, array, count = records[0]
    tag = f'RepairState_{name}'
    for symbol in (owner, predicate, callback, tag):
        if re.search(rf'\b{symbol}\b', _blank(header)):
            return []
    start, end = find(source, name)
    head = _blank(source[:start])
    if not re.search(rf'\bextern\s+void\s*\*\s*{owner}\s*;', head):
        return []
    if not re.search(rf'\bvoid\s+{callback}\s*\(void\)\s*;', head):
        return []
    # The observed halfword and byte stores share a register. Compose the
    # signed-layout intermediate with the library's checked unsigned view.
    typed = (
        'typedef struct {\n'
        f'    void (*{slot})(void);\n    u8 pad04[0x81];\n    u8 {byte};\n'
        f'    u8 pad86[0x9A];\n    s16 {array}[{count}];\n'
        f'}} {tag};\n\nextern {tag} *{owner};\n'
        f's32 {predicate}(void);\nvoid {callback}(void);\n\n'
        f'void {name}(void) {{\n    s16 *details = {owner}->{array};\n'
        f'    if ({predicate}() == 0) {{\n        return;\n    }}\n'
        f'    {owner}->{byte} = details[{int(site["index"], 16) // 2}] = {site["value"]};\n'
        f'    {owner}->{slot} = {callback};\n}}\n'
    )
    if source[end:].strip() or len(re.findall(r'\b[A-Za-z_]\w*\s*\([^;{}]*\)\s*\{', head)):
        return []
    try:
        children = library_registry.run_rule(_RULE, source=typed, name=name, asm=asm, header=header)
    except (OSError, RuntimeError):
        return []
    return [(FAMILY, child) for _, child in children]
