"""Typed nested state forwarding for a linked sprintf with one literal decimal conversion."""

import hashlib
import json
import re

from decomprepair import m2c_field_record_view as record_view
from decomprepair import mips_return_paths
from decomprepair.integer_repair_support import IDENT, edit, view

from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from . import return_contract_evidence
from .callback_symbol_evidence import _link_pair, _offset, _word

_NUM = r'(?:0x[0-9A-Fa-f]{1,4}|0|[1-9][0-9]{0,4})'
_FACT = re.compile(rf'^/\* decompdecomp SDK nested formatter: ({IDENT}) ({IDENT}) ({IDENT}) ([0-9]+) ([0-9a-f]{{64}}) \*/$', re.M)
_SOURCE = re.compile(
    rf'\{{\s*void \*(?P<child>{IDENT});\s*s8 \*(?P<base>{IDENT});\s*'
    rf'do\s*\{{\s*(?P=child) = \(\*\(s32 \*\*\)\(\(s8 \*\)(?P<owner>{IDENT}) \+ (?P<link>{_NUM})\)\);\s*'
    rf'\}}\s*while \(0\);\s*(?P<inner>{IDENT}) = (?P=child);\s*(?P=base) = \(s8 \*\)(?P=owner);\s*'
    rf'\(\*\(u16 \*\)\((?P=base) \+ (?P<number>{_NUM})\)\) = '
    rf'\(u16\) \(\*\(u16 \*\)\(\(s8 \*\)(?P=child) \+ (?P<inner_number>{_NUM})\)\);\s*'
    rf'(?P<callee>{IDENT})\((?P=owner) \+ (?P<label>{_NUM}), "(?P<format>[^"\\\n]{{1,63}})", '
    rf'\(\*\(u16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P=number)\)\), &(?P=inner)\);\s*'
    rf'\(\*\(u16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P<setting>{_NUM})\)\) = '
    rf'\(u16\) \(\*\(u16 \*\)\(\(s8 \*\)(?P=inner) \+ (?P<inner_setting>{_NUM})\)\);\s*'
    rf'\(\*\(s16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P<previous>{_NUM})\)\) = -1;\s*'
    rf'\(\*\(s16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P<next_index>{_NUM})\)\) = '
    rf'\(s16\) \(\(\*\(s16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P=previous)\)\) \+ 1\);\s*'
    rf'\(\*\(s16 \*\)\(\(s8 \*\)(?P=owner) \+ (?P<remote>{_NUM})\)\) = -1;\s*'
    rf'\(\*\(s32 \*\*\)\(\(s8 \*\)(?P=owner) \+ 0\)\) = &(?P<callback>{IDENT});\s*\}}',
)


def _literal_size(text):
    # With no flags, precision, widths or star arguments, a promoted u16
    # needs at most five decimal digits. Include the terminating zero.
    if not text.isascii() or not text.isprintable() or not re.fullmatch(r'(?:[^%]|%%)*%d(?:[^%]|%%)*', text):
        return None
    return len(text.replace('%%', '%')) - 2 + 5 + 1


def _fields(site, label_size):
    def offset(key):
        return int(site[key], 0)

    inner = [(offset('inner_number'), ('u16', 2)), (offset('inner_setting'), ('u16', 2))]
    outer = [(0, ('void *', 4)), (offset('link'), ('void *', 4)), (offset('number'), ('u16', 2)),
             (offset('label'), ('char', label_size))]
    outer.extend((offset(key), (kind, 2)) for key, kind in (
        ('setting', 'u16'), ('previous', 's16'), ('next_index', 's16'), ('remote', 's16'),
    ))
    for fields in (inner, outer):
        end = 0
        for at, (kind, size) in sorted(fields):
            alignment = 1 if kind == 'char' else size
            if at < end or at % alignment or at + size > 0x4000:
                return None
            end = at + size
    return dict(sorted(outer)), dict(sorted(inner))


def _relocations(row):
    items = json.loads(row['relocs'] or '[]')
    result = {(offset, kind): address for offset, kind, address in items}
    return result if len(result) == len(items) else {}


def _target_layout(fn, site, big_endian):
    """Bind the relocations and all stores in the single-formatter schedule."""
    code = dict(fn).get('target')
    if not code or len(code) != 44 * 4:
        return None
    words, relocs = words_of(code, big_endian), _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    inner = _link_pair(words, relocs, 6, 7)
    literal = _link_pair(words, relocs, 10, 13)
    callback = _link_pair(words, relocs, 26, 29)
    if not (owner and inner and literal and callback):
        return None
    if (owner[0], inner[0], literal[0], callback[0]) != (3, 7, 5, 14):
        return None
    if (_link_pair(words, relocs, 19, 20) != owner or words[17] >> 16 != 0x3C19
            or relocs.get((68, R_MIPS_HI16)) != inner[1] or relocs.get((72, R_MIPS_LO16)) != inner[1]
            or (((words[17] & 0xFFFF) << 16) + _offset(words[18])) & 0xFFFFFFFF != inner[1]):
        return None
    def offset(key):
        return int(site[key], 0)

    lw, sw, lh, lhu, sh, addiu = 35, 43, 33, 37, 41, 9
    expected = {
        2: _word(lw, 3, 2, 0), 3: _word(addiu, 29, 29, -24), 4: _word(sw, 29, 31, 20),
        5: _word(lw, 2, 14, offset('link')), 8: _word(sw, 7, 14, 0),
        9: _word(lhu, 14, 24, offset('inner_number')), 11: _word(sh, 2, 24, offset('number')),
        12: _word(lw, 3, 2, 0), 14: _word(lhu, 2, 6, offset('number')),
        16: _word(addiu, 2, 4, offset('label')), 18: _word(lw, 25, 25, _offset(words[18])),
        21: _word(lw, 3, 9, 0), 22: _word(lhu, 25, 8, offset('inner_setting')),
        23: _word(addiu, 0, 4, -1), 24: _word(sh, 9, 8, offset('setting')), 25: _word(lw, 3, 10, 0),
        27: _word(sh, 10, 4, offset('previous')), 28: _word(lw, 3, 2, 0),
        30: _word(lh, 2, 11, offset('previous')), 31: 0, 32: _word(addiu, 11, 12, 1),
        33: _word(sh, 2, 12, offset('next_index')), 34: _word(lw, 3, 13, 0), 35: 0,
        36: _word(sh, 13, 4, offset('remote')), 37: _word(lw, 3, 15, 0), 38: 0,
        39: _word(sw, 15, 14, 0), 40: _word(lw, 29, 31, 20), 41: _word(addiu, 29, 29, 24), 42: JR_RA, 43: 0,
    }
    if any(words[i] != word for i, word in expected.items()):
        return None
    callee = relocs.get((60, R_MIPS_26))
    if not callee or words[15] >> 26 != 3:
        return None
    call_pc = fn['vram'] + 16 * 4
    if (call_pc & 0xF0000000) | ((words[15] & 0x03FFFFFF) << 2) != callee:
        return None
    addresses = owner[1], inner[1], literal[1], callback[1], callee
    return addresses if len(set(addresses)) == len(addresses) else None


def _typed_callback_store(source, owner):
    owner = re.escape(owner)
    raw = rf'\*\s*\(\s*void\s*\(\*\*\)\(void\)\s*\)\s*{owner}\s*=\s*{IDENT}\s*;'
    if re.search(raw, source):
        return True
    first_members = re.finditer(
        rf'\btypedef struct(?:\s+{IDENT})?\s*{{\s*void\s*\(\*(?P<field>{IDENT})\)\(void\);[^{{}}]*}}\s*(?P<tag>{IDENT})\s*;',
        source,
    )
    return any(re.search(rf'\bextern\s+{record["tag"]}\s*\*\s*{owner}\s*;', source)
               and re.search(rf'\b{owner}\s*->\s*{record["field"]}\s*=\s*&?{IDENT}\s*;', source)
               for record in first_members)


def _callback_contract(net, store, proj, row, owner, owner_address, big_endian, scratch_returns=None, exclude=""):
    name = row['name']
    source = row['matched_source'] if row['status'] == 'matched' else row['best_source']
    source = _blank(source or '')
    span = find(source, name)
    if not span or not re.match(rf'\s*void\s+{re.escape(name)}\s*\(\s*void\s*\)\s*{{', source[slice(*span)]):
        return False
    if row['status'] == 'matched':
        return True
    limit = 1024 if scratch_returns else 512
    if row['status'] != 'open' or not row['target'] or len(row['target']) > limit or not row['asm']:
        return False
    # The provisional declaration needs independent field and return evidence.
    # Each exit leaves the same relocated owner-slot address in v0.
    result = mips_return_paths.read(net._asm_text(row, proj))
    if any(use['use'] == 'consumed'
           for _, caller in return_contract_evidence._callers(net, proj, row)
           for use in mips_return_paths.caller_use(caller, name)):
        return False
    if not result or result['truncated'] or not result['exits']:
        return False
    words, relocs = words_of(row['target'], big_endian), _relocations(row)
    if scratch_returns:
        if not scratch_returns(words, relocs, result['exits'], owner_address):
            return False
    else:
        for exit_ in result['exits']:
            definitions = exit_['definitions']
            if not definitions or any(not 0 < index < len(words)
                                      or _link_pair(words, relocs, index - 1, index) != (2, owner_address)
                                      for index in definitions):
                return False
    siblings = store.all(
        "SELECT matched_source,relocs FROM functions WHERE project_id=? AND status='matched' "
        "AND gone_mark IS NULL AND name != ? AND relocs LIKE ? ORDER BY abs(vram - ?) LIMIT 24",
        proj['id'], exclude, f'%{owner_address}]%', row['vram'],
    )
    return any(owner_address in _relocations(sibling).values()
               and _typed_callback_store(_blank(sibling['matched_source'] or ''), owner) for sibling in siblings)


def without_facts(source):
    return _FACT.sub('', source)


def evidence(net, store, proj, cfg, console, fn, source):
    from ..network import NetworkError
    from .sdk_nested_forward import _verified_sdk

    if 'sprintf(' not in source or not all(hasattr(net, attr) for attr in ('reader', 'symbols', '_asm_text')):
        return []
    part = view(source, fn['name'])
    site = _SOURCE.fullmatch(source[part.opening:part.end].rstrip()) if part else None
    if not site or site['callee'] != 'sprintf':
        return []
    size = _literal_size(site['format'])
    if size is None or not _fields(site, size):
        return []
    links = _target_layout(fn, site, console.big_endian)
    if not links:
        return []
    owner, inner, literal, callback, callee = links
    symbols = net.symbols(proj['id'])
    if (symbols.resolve(site['owner']) != owner or symbols.resolve(site['inner']) != inner
            or site['callback'] == fn['name']):
        return []
    literal_bytes = site['format'].encode('ascii') + b'\0'
    try:
        if net.reader(proj, fn)(literal, len(literal_bytes)) != literal_bytes:
            return []
    except (OSError, ValueError, KeyError, NetworkError):
        return []
    rows = store.all(
        'SELECT id,name,vram,status,size,target,relocs,meta,matched_source,best_source,asm,rom_offset,unit '
        'FROM functions WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?) LIMIT 3',
        proj['id'], callee, callback,
    )
    by_address = {row['vram']: row for row in rows}
    if len(rows) != 2 or set(by_address) != {callee, callback}:
        return []
    sdk, target = by_address[callee], by_address[callback]
    if (sdk['name'] != site['callee'] or target['name'] != site['callback']
            or not _verified_sdk(proj, cfg, sdk, 'sprintf')
            or not _callback_contract(net, store, proj, target, site['owner'], owner, console.big_endian)):
        return []
    digest = hashlib.sha256(site[0].encode()).hexdigest()
    return [f'/* decompdecomp SDK nested formatter: {site["owner"]} {site["inner"]} {target["name"]} {size} {digest} */']


def variants(source, part, name, header, callees, family):
    facts = set(_FACT.findall(callees))
    if not facts:
        return []
    site = _SOURCE.fullmatch(source[part.opening:part.end].rstrip())
    if not site or site['callee'] != 'sprintf':
        return []
    size = _literal_size(site['format'])
    owner, inner, callback = (site[key] for key in ('owner', 'inner', 'callback'))
    digest = hashlib.sha256(site[0].encode()).hexdigest()
    if size is None or (owner, inner, callback, str(size), digest) not in facts:
        return []
    layouts = _fields(site, size)
    if not layouts:
        return []
    outer, nested = layouts
    tags = f'RepairOwner_{name}', f'RepairInner_{name}'
    start, _ = find(source, name)
    head = part.clean[:start]
    owner_decl = re.search(rf'^extern u8 \*{re.escape(owner)};', head, re.M)
    inner_decl = re.search(rf'^extern void \*{re.escape(inner)};', head, re.M)
    proto = re.search(r'^s32 sprintf\(void \*, s32 \*, u16, void \*\*\);', head, re.M)
    callback_decl = re.search(rf'^extern s32 {re.escape(callback)};', head, re.M)
    if not (owner_decl and inner_decl and proto and callback_decl):
        return []
    for symbol in (owner, inner, 'sprintf', callback):
        ref = re.compile(rf'\b{re.escape(symbol)}\b')
        if ref.search(_blank(header)) or len(ref.findall(head)) != 1:
            return []
    if any(re.search(rf'\b{tag}\b', part.clean + _blank(header)) for tag in tags):
        return []
    def offset(key):
        return int(site[key], 0)

    link, label = offset('link'), offset('label')
    outer[link] = (tags[1] + ' *', 4)
    records = record_view._record(tags[1], nested) + record_view._record(tags[0], outer)
    records = records.replace('void *m0;', 'void (*m0)(void);').replace(f'char m{label:X};', f'char m{label:X}[{size}];')
    def member(key):
        return f'm{offset(key):X}'

    replacement = (
        f'{{\n    {inner} = {owner}->{member("link")};\n'
        f'    {owner}->{member("number")} = {inner}->{member("inner_number")};\n'
        f'    sprintf({owner}->{member("label")}, "{site["format"]}", {owner}->{member("number")});\n'
        f'    {owner}->{member("setting")} = {inner}->{member("inner_setting")};\n'
        f'    {owner}->{member("previous")} = -1;\n'
        f'    {owner}->{member("next_index")} = {owner}->{member("previous")} + 1;\n'
        f'    {owner}->{member("remote")} = -1;\n'
        f'    {owner}->m0 = {callback};\n}}'
    )
    edits = [
        (owner_decl.start(), owner_decl.end(), records + f'extern {tags[0]} *{owner};'),
        (inner_decl.start(), inner_decl.end(), f'extern {tags[1]} *{inner};'),
        (proto.start(), proto.end(), 's32 sprintf(char *, const char *, ...);'),
        (callback_decl.start(), callback_decl.end(), f'void {callback}(void);'),
        (part.opening, part.opening + site.end(), replacement),
    ]
    return [(family, edit(source, edits))]
