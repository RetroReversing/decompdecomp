"""Typed nested timer scaling and a linked, delay-slot-aware halfword call."""

import hashlib
import re

from decomprepair import m2c_field_record_view as record_view
from decomprepair.integer_repair_support import IDENT, edit, view

from ..arch.mips import _mips_uses
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from .callback_symbol_evidence import _link_pair, _offset, _word
from .sdk_nested_formatter import _callback_contract, _relocations

FAMILY = 'project_bounded_timer_scale'
_FACT = re.compile(r'^/\* decompdecomp project timer scale: ([0-9a-f]{64}) ([0-9]+) ([0-9]+) ([0-9]+) \*/$', re.M)
_INT = r'(?:0[xX][0-9A-Fa-f]{1,4}|0|[1-9][0-9]{0,4})'
_SOURCE = re.compile(
    rf'\{{\s*s16 (?P<level>{IDENT});\s*void \*(?P<unused>{IDENT});\s*s8 \*(?P<temp>{IDENT});\s*'
    rf'(?P<inner>{IDENT}) = \*\(void \*\*\)\(\(s8 \*\)(?P<owner>{IDENT}) \+ 0xC\);\s*'
    rf'(?P<timer>\*\(s32 \*\)\(\(s8 \*\)(?P=owner) \+ 0x1C\)) = '
    rf'\*\(s16 \*\)\((?P<times>{IDENT}) \+ \*\(u16 \*\)\(\(s8 \*\)(?P=inner) \+ 0x22\) \* 2\) & 0xFF;\s*'
    rf'(?P=timer) = \((?P=timer) \* 3125\) << 4;\s*'
    rf'(?P=temp) = \(s8 \*\)(?P=inner);\s*'
    rf'(?P<field>\*\(u16 \*\)\(\(s8 \*\)(?P=owner) \+ 0x120\)) = '
    rf'\*\(u16 \*\)\((?P<levels>{IDENT}) \+ \*\(u16 \*\)\((?P=temp) \+ 0x22\) \* 0x16\);\s*'
    rf'(?P=level) = \*\(s16 \*\)\(\(s8 \*\)(?P=owner) \+ 0x120\);\s*'
    rf'if \((?P=level) == 0\) \{{\s*(?P=field) = 0x64;\s*\}} else \{{\s*'
    rf'(?P=field) = (?P=level) \* 0xA;\s*\}}\s*'
    rf'(?P<callee>{IDENT})\((?P<a0>{_INT}), (?P<a1>{_INT}), (?P<a2>{_INT})\);\s*'
    rf'\*\(void \(\*\*\)\(void\)\)(?P=owner) = (?P<callback>{IDENT});\s*\}}',
)


def without_facts(source):
    return _FACT.sub('', source)


def _site(source, part):
    hit = _SOURCE.fullmatch(source[part.opening:part.end].rstrip()) if part else None
    if not hit:
        return None
    names = ('level', 'unused', 'temp', 'owner', 'inner', 'times', 'levels', 'callee', 'callback')
    return hit if len({hit[key] for key in names}) == len(names) else None


def _constant(word, register):
    return _offset(word) if word >> 16 == (0x2400 | register) else None


def _linked_layout(fn, big_endian):
    code = dict(fn).get('target')
    if not code or len(code) != 69 * 4:
        return None
    words, relocs = words_of(code, big_endian), _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    inner = _link_pair(words, relocs, 6, 7)
    callback = _link_pair(words, relocs, 62, 63)
    if not owner or not inner or not callback or (owner[0], inner[0], callback[0]) != (7, 3, 9):
        return None
    if _link_pair(words, relocs, 59, 60) != owner:
        return None
    pools = []
    for high, low, register in ((10, 13, 8), (14, 43, 15)):
        address = relocs.get((high * 4, R_MIPS_HI16))
        if (address is None or address % 2 or relocs.get((low * 4, R_MIPS_LO16)) != address
                or words[high] >> 16 != (0x3C00 | register)
                or (((words[high] & 0xFFFF) << 16) + _offset(words[low])) & 0xFFFFFFFF != address):
            return None
        pools.append(address)
    args = tuple(_constant(words[index], reg) for index, reg in ((58, 4), (20, 5), (36, 6)))
    if any(value is None or not 0 <= value <= 32767 for value in args):
        return None
    lw, sw, lh, lhu, sh, addiu = 35, 43, 33, 37, 41, 9
    # The shift/add sequence forms 3125 times the masked input, then
    # shifts it four places. The table index sequence multiplies the level index by 22.
    expected = {
        2: _word(lw, 7, 2, 0), 3: _word(addiu, 29, 29, -24), 4: _word(sw, 29, 31, 20),
        5: _word(lw, 2, 14, 12), 8: _word(sw, 3, 14, 0), 9: _word(lhu, 14, 24, 0x22),
        11: 0x0018C840, 12: 0x01194021, 13: _word(lh, 8, 8, _offset(words[13])),
        15: 0x310900FF, 16: _word(sw, 2, 9, 0x1C), 17: _word(lw, 7, 2, 0),
        18: _word(addiu, 0, 25, 100), 19: _word(lw, 2, 10, 0x1C),
        21: 0x000A5880, 22: 0x016A5823, 23: 0x000B5900, 24: 0x016A5821,
        25: 0x000B5880, 26: 0x016A5823, 27: 0x000B5880, 28: 0x016A5821,
        29: 0x000B5880, 30: 0x016A5821, 31: 0x000B5900, 32: _word(sw, 2, 11, 0x1C),
        33: _word(lw, 3, 12, 0), 34: _word(lw, 7, 24, 0), 35: _word(lhu, 12, 13, 0x22),
        37: 0x000D7080, 38: 0x01CD7023, 39: 0x000E7080, 40: 0x01CD7023,
        41: 0x000E7040, 42: 0x01EE7821, 43: _word(lhu, 15, 15, _offset(words[43])), 44: 0,
        45: _word(sh, 24, 15, 0x120), 46: _word(lw, 7, 2, 0), 47: 0, 48: _word(lh, 2, 4, 0x120),
        49: 0, 50: 0x14800003, 51: 0x00044080, 52: 0x10000004, 53: _word(sh, 2, 25, 0x120),
        54: 0x01044021, 55: 0x00084040, 56: _word(sh, 2, 8, 0x120),
        61: _word(lw, 7, 10, 0), 64: _word(sw, 10, 9, 0),
        65: _word(lw, 29, 31, 20), 66: _word(addiu, 29, 29, 24), 67: JR_RA, 68: 0,
    }
    if not all(words[i] == expected_word for i, expected_word in expected.items()):
        return None
    callee = relocs.get((228, R_MIPS_26))
    if not callee or words[57] >> 26 != 3 or (((fn['vram'] + 232) & 0xF0000000) | ((words[57] & 0x03FFFFFF) << 2)) != callee:
        return None
    addresses = owner[1], inner[1], *pools, callback[1], callee
    return (*addresses, args) if len(set(addresses)) == len(addresses) else None


def _callback_scratch(words, relocs, exits, owner):
    # The only surviving writes are loads through the owner slot. The
    # opaque paths end after a call and contain no observed result use.
    if len(words) != 136 or {index for item in exits for index in item['definitions']} != {-1, 12, 31}:
        return False
    if _link_pair(words, relocs, 0, 1) != (6, owner) or _link_pair(words, relocs, 22, 24) != (6, owner):
        return False
    if words[12] != _word(35, 6, 2, 0) or words[31] != _word(35, 6, 2, 0):
        return False
    for word in (*words[2:12], *words[25:31]):
        uses = _mips_uses(word)
        if uses is None or 6 in uses[1]:
            return False
    return True


def _callee_contract(row, big_endian):
    name, code = row['name'], row['target']
    source = _blank(row['matched_source'] or row['best_source'] or '')
    span = find(source, name)
    definition = re.match(rf'\s*(?:s16|short)\s+{name}\s*\(([^()]*)\)\s*{{', source[slice(*span)]) if span else None
    if not definition or not code or len(code) % 4 or len(code) > 1024:
        return False
    from decomprepair import callee_contracts

    if callee_contracts.signature('s16', definition[1], named=True) != ('s16', ('s16', 's16', 's16')):
        return False
    words = words_of(code, big_endian)
    if len(words) < 20:
        return False
    # The first halfword is sign-read before the range branch. The second
    # is explicitly sign-extended and the third is reloaded from its home.
    return (words[0] == _word(9, 29, 29, -56) and words[1] == _word(43, 29, 4, 56)
            and words[2] == _word(33, 29, 15, 58) and words[4:7] == [0x00058400, 0x00107403, 0x29E10007]
            and words[11] == _word(43, 29, 6, 64) and _word(33, 29, 7, 66) in words[12:]
            and words[-6] == _word(33, 29, 2, 54) and words[-2:] == [JR_RA, _word(9, 29, 29, 56)])


def evidence(net, store, proj, console, fn, source):
    if '* 3125) << 4' not in source or not hasattr(net, 'symbols'):
        return []
    part = view(source, fn['name'])
    site = _site(source, part)
    if not site:
        return []
    linked = _linked_layout(fn, console.big_endian)
    if not linked:
        return []
    owner, inner, times, levels, callback, callee, args = linked
    if sorted(args) != sorted(int(site[key], 0) for key in ('a0', 'a1', 'a2')):
        return []
    symbols = net.symbols(proj['id'])
    if any(symbols.resolve(site[key]) != addr for key, addr in (
        ('owner', owner), ('inner', inner), ('times', times), ('levels', levels),
    )):
        return []
    rows = store.all(
        'SELECT id,name,vram,status,target,relocs,matched_source,best_source,asm,rom_offset,unit '
        'FROM functions WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?) LIMIT 3',
        proj['id'], callback, callee,
    )
    by_address = {row['vram']: row for row in rows}
    if len(rows) != 2 or set(by_address) != {callback, callee}:
        return []
    target, call = by_address[callback], by_address[callee]
    if (target['name'] != site['callback'] or call['name'] != site['callee']
            or not _callee_contract(call, console.big_endian)
            or not _callback_contract(net, store, proj, target, site['owner'], owner, console.big_endian,
                                      _callback_scratch, exclude=fn['name'])):
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    return [f'/* decompdecomp project timer scale: {digest} {args[0]} {args[1]} {args[2]} */']


def variants(source, name, header='', callees=''):
    witnesses = _FACT.findall(callees)
    if not witnesses:
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    args = [parts[1:] for parts in witnesses if parts[0] == digest]
    if len(args) != 1:
        return []
    site = _site(source, view(source, name))
    if not site:
        return []
    owner, inner, times, levels, callee, callback = (
        site[key] for key in ('owner', 'inner', 'times', 'levels', 'callee', 'callback')
    )
    root_type, inner_type, entry_type = (f'Repair{kind}_{name}' for kind in ('Owner', 'Inner', 'LevelEntry'))
    start, end = find(source, name)
    head = _blank(source[:start])
    if re.search(r'#|\b(?:volatile|restrict|asm|__asm__)\b', head) or source[end:].strip():
        return []
    declarations = (
        (rf'^extern void \*{owner};', owner, f'extern {root_type} *{owner};'),
        (rf'^extern void \*{inner};', inner, f'extern {inner_type} *{inner};'),
        (rf'^extern char {times}\[\];', times, f'extern s16 {times}[];'),
        (rf'^extern char {levels}\[\];', levels, f'extern {entry_type} {levels}[];'),
        (rf'^extern void {callee}\(s32, s32, s32\);', callee, f's16 {callee}(s16, s16, s16);'),
        (rf'^extern void {callback}\(void\);', callback, f'void {callback}(void);'),
    )
    common = _blank(header)
    if any(re.search(rf'\b{tag}\b', head + common) for tag in (root_type, inner_type, entry_type)):
        return []
    edits = []
    for pattern, symbol, replacement in declarations:
        declaration = re.search(pattern, head, re.M)
        reference = re.compile(rf'\b{symbol}\b')
        if not declaration or reference.search(common) or len(reference.findall(head)) != 1:
            return []
        edits.append((*declaration.span(), replacement))
    outer = {0: ('void *', 4), 0xC: (inner_type + ' *', 4), 0x1C: ('s32', 4), 0x120: ('u16', 2)}
    records = (record_view._record(inner_type, {0x22: ('u16', 2)})
               + record_view._record(root_type, outer).replace('void *m0;', 'void (*m0)(void);')
               + record_view._record(entry_type, {0: ('u16', 2), 2: ('char', 20)})
               .replace('char m2;', 'char m2[0x14];'))
    a0, a1, a2 = args[0]
    local = site['level']
    # The preceding store masks to one byte, so 3125*x and its four-bit
    # shift are represented exactly in s32 for every possible input.
    body = (
        f'void {name}(void) {{\n    s16 {local};\n\n'
        f'    {inner} = {owner}->mC;\n    {owner}->m1C = {times}[{inner}->m22] & 0xFF;\n'
        f'    {owner}->m1C *= 50000;\n    {owner}->m120 = {levels}[{inner}->m22].m0;\n'
        f'    {local} = (s16){owner}->m120;\n    if ({local} == 0) {{\n        {owner}->m120 = 100;\n'
        f'    }} else {{\n        {owner}->m120 = {local} * 10;\n    }}\n'
        f'    {callee}({a0}, {a1}, {a2});\n    {owner}->m0 = {callback};\n}}'
    )
    first = min(at for at, _, _ in edits)
    edits = [(at, end, (records + '\n' if at == first else '') + text) for at, end, text in edits]
    return [(FAMILY, edit(source, [*edits, (start, end, body)]))]
