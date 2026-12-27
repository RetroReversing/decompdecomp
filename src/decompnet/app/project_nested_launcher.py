"""Typed forwarding into a linked project callback launcher."""

import hashlib
import re

from decomprepair import m2c_field_record_view as record_view
from decomprepair import mips_return_paths
from decomprepair.integer_repair_support import IDENT, edit, view

from ..arch.mips import _mips_uses
from ..arch.mips_arity_evidence import _branches
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from .callback_symbol_evidence import _link_pair, _offset, _word
from .sdk_nested_formatter import _callback_contract, _relocations

FAMILY = 'project_nested_launcher_forward'
_FACT = re.compile(r'^/\* decompdecomp project nested launcher: ([0-9a-f]{64}) \*/$', re.M)
_SOURCE = re.compile(
    rf'\{{\s*void \*(?P<temp>{IDENT});\s*'
    rf'(?P=temp) = M2C_FIELD\((?P<owner>{IDENT}), M2C_UNK \*\*, 0xC\);\s*'
    rf'(?P<inner>{IDENT}) = (?P=temp);\s*'
    rf'M2C_FIELD\((?P=owner), s16 \*, 0x74\) = \(s16\) M2C_FIELD\((?P=temp), s16 \*, 0x74\);\s*'
    rf'(?P<launcher>{IDENT})\(&(?P<launch>{IDENT}), (?P<key>0x[0-7][0-9A-Fa-f]{{3}}), (?P<flag>[01]), &(?P=inner)\);\s*'
    rf'M2C_FIELD\((?P=owner), s16 \*, 0x22\) = 1;\s*'
    rf'M2C_FIELD\((?P=owner), f32 \*, 0x64\) = 0\.0f;\s*'
    rf'M2C_FIELD\((?P=owner), M2C_UNK \*\*, 0x120\) = &(?P<settings>{IDENT});\s*'
    rf'M2C_FIELD\((?P=owner), f32 \*, 0x128\) = 0\.0f;\s*'
    rf'M2C_FIELD\((?P=owner), f32 \*, 0x12C\) = 0\.0f;\s*'
    rf'M2C_FIELD\((?P=owner), f32 \*, 0x124\) = 1\.0f;\s*'
    rf'M2C_FIELD\((?P=owner), s16 \*, 0x80\) = 0;\s*'
    rf'M2C_FIELD\(&(?P=settings), s16 \*, 0\) = 3;\s*'
    rf'M2C_FIELD\(&(?P=settings), s16 \*, 0x58\) = 8;\s*'
    rf'M2C_FIELD\(&(?P=settings), s16 \*, 0x5A\) = 8;\s*'
    rf'M2C_FIELD\(&(?P=settings), s16 \*, 0x5C\) = 6;\s*'
    rf'M2C_FIELD\((?P=owner), u16 \*, 0x158\) = \(u16\) M2C_FIELD\((?P=inner), u16 \*, 0x16A\);\s*'
    rf'M2C_FIELD\((?P=owner), M2C_UNK \*\*, 0\) = &(?P<next>{IDENT});\s*\}}',
)


def _site(source, part):
    hit = _SOURCE.fullmatch(source[part.opening:part.end].rstrip()) if part else None
    return hit if hit and len(set(hit.group(key) for key in (
        'owner', 'inner', 'settings', 'launch', 'next', 'launcher', 'temp',
    ))) == 7 else None


def without_facts(text):
    return _FACT.sub('', text)


def _linked_layout(fn, site, big_endian):
    code = dict(fn).get('target')
    if not code or len(code) != 58 * 4:
        return None
    words, relocs = words_of(code, big_endian), _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    inner = _link_pair(words, relocs, 6, 7)
    launch = _link_pair(words, relocs, 10, 11)
    settings = _link_pair(words, relocs, 23, 26)
    continuation = _link_pair(words, relocs, 49, 52)
    if not (owner and inner and launch and settings and continuation):
        return None
    if (owner[0], inner[0], launch[0], settings[0], continuation[0]) != (2, 7, 4, 3, 10):
        return None
    if (_link_pair(words, relocs, 16, 17) != owner or words[45] >> 16 != 0x3C19
            or relocs.get((180, R_MIPS_HI16)) != inner[1] or relocs.get((184, R_MIPS_LO16)) != inner[1]
            or (((words[45] & 0xFFFF) << 16) + _offset(words[46])) & 0xFFFFFFFF != inner[1]):
        return None
    lw, sw, lh, lhu, sh, swc1, addiu = 35, 43, 33, 37, 41, 57, 9
    expected = {
        2: _word(lw, 2, 3, 0), 3: _word(addiu, 29, 29, -24), 4: _word(sw, 29, 31, 20),
        5: _word(lw, 3, 14, 12), 8: _word(sw, 7, 14, 0), 9: _word(lh, 14, 24, 0x74),
        12: _word(addiu, 0, 5, int(site['key'], 16)), 13: _word(addiu, 0, 6, int(site['flag'])),
        15: _word(sh, 3, 24, 0x74), 18: _word(lw, 2, 8, 0), 19: _word(addiu, 0, 25, 1),
        20: _word(sh, 8, 25, 0x22), 21: 0x44800000, 22: _word(lw, 2, 9, 0),
        24: _word(swc1, 9, 0, 0x64), 25: _word(lw, 2, 10, 0), 27: _word(sw, 10, 3, 0x120),
        28: _word(lw, 2, 11, 0), 29: 0x3C013F80, 30: _word(swc1, 11, 0, 0x128),
        31: _word(lw, 2, 12, 0), 32: 0x44812000, 33: _word(swc1, 12, 0, 0x12C),
        34: _word(lw, 2, 13, 0), 35: _word(addiu, 0, 4, 8), 36: _word(swc1, 13, 4, 0x124),
        37: _word(lw, 2, 14, 0), 38: _word(addiu, 0, 15, 3), 39: _word(sh, 14, 0, 0x80),
        40: _word(addiu, 0, 24, 6), 41: _word(sh, 3, 15, 0), 42: _word(sh, 3, 4, 0x58),
        43: _word(sh, 3, 4, 0x5A), 44: _word(sh, 3, 24, 0x5C), 46: _word(lw, 25, 25, _offset(words[46])),
        47: _word(lw, 2, 9, 0), 48: _word(lhu, 25, 8, 0x16A), 50: _word(sh, 9, 8, 0x158),
        51: _word(lw, 2, 11, 0), 53: _word(sw, 11, 10, 0), 54: _word(lw, 29, 31, 20),
        55: _word(addiu, 29, 29, 24), 56: JR_RA, 57: 0,
    }
    if any(words[i] != word for i, word in expected.items()):
        return None
    launcher = relocs.get((56, R_MIPS_26))
    pc = fn['vram'] + 60
    if words[14] >> 26 != 3 or ((pc & 0xF0000000) | ((words[14] & 0x03FFFFFF) << 2)) != launcher:
        return None
    addresses = owner[1], inner[1], settings[1], launch[1], continuation[1], launcher
    return addresses if len(set(addresses)) == len(addresses) else None


def _unused_entry_a3(words):
    """Check both paths before the work-list load replaces the incoming a3."""
    if len(words) != 91:
        return False
    branches = _branches(words)
    if branches is None or {i: target for i, target in branches.items() if i <= 16} != {8: 12, 10: 87}:
        return False
    if words[15] != _word(35, 2, 7, 0) or words[89:] != [JR_RA, 0]:
        return False
    # The load delay instruction also must not see the entry value.
    for index in (*range(17), 87, 88, 89, 90):
        word = words[index]
        use = _mips_uses(word)
        if use is None or 7 in use[0] or word >> 26 == 3 or (word == JR_RA and index != 89):
            return False
    return True


def _launcher_abi(net, proj, row, big_endian):
    code = row['target']
    if not code or len(code) != 91 * 4 or not row['asm']:
        return False
    words = words_of(code, big_endian)
    if not _unused_entry_a3(words):
        return False
    # The saved address argument is stored into the allocated entry, the key
    # is compared unsigned, and the saved flag controls an optional link.
    required = {
        7: _word(43, 29, 4, 32), 9: _word(43, 29, 6, 40), 22: _word(35, 29, 9, 32),
        25: _word(43, 7, 5, 16), 26: _word(43, 7, 9, 0), 33: 0x00AA082B,
        54: _word(43, 29, 7, 28), 55: _word(35, 29, 11, 40),
        56: _word(35, 29, 7, 28), 57: 0x11600005, 11: 0x00001025, 84: 0x00E01025,
    }
    if any(words[i] != word for i, word in required.items()):
        return False
    if [i for i, word in enumerate(words) if word >> 26 == 3] != [53]:
        return False
    if any((use := _mips_uses(word)) is None or (7 in use[1] and i not in (15, 56))
           for i, word in enumerate(words)):
        return False
    result = mips_return_paths.read(net._asm_text(row, proj))
    return bool(result and not result['truncated'] and result['exits']
                and {index for exit_ in result['exits'] for index in exit_['definitions']} == {11, 84})


def evidence(net, store, proj, console, fn, source):
    from ..network import NetworkError

    if 'M2C_FIELD(&' not in source or not all(hasattr(net, attr) for attr in ('reader', 'symbols', '_asm_text')):
        return []
    site = _site(source, view(source, fn['name']))
    if not site:
        return []
    linked = _linked_layout(fn, site, console.big_endian)
    if not linked:
        return []
    owner, inner, settings, launch, continuation, launcher = linked
    if owner % 4 or inner % 4 or settings % 2:
        return []
    try:
        backing = net.reader(proj, fn)(settings, 0x5E)
    except (NetworkError, OSError, ValueError, KeyError):
        return []
    if backing is None or len(backing) != 0x5E:
        return []
    symbols = net.symbols(proj['id'])
    if any(symbols.resolve(site[key]) != address for key, address in (
        ('owner', owner), ('inner', inner), ('settings', settings),
    )):
        return []
    rows = store.all(
        'SELECT id,name,vram,status,target,relocs,matched_source,best_source,asm,rom_offset,unit '
        'FROM functions WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?,?) LIMIT 4',
        proj['id'], launch, continuation, launcher,
    )
    decoded = {row['vram']: row for row in rows}
    if len(rows) != 3 or set(decoded) != {launch, continuation, launcher}:
        return []
    if any(decoded[address]['name'] != site[key] for address, key in (
        (launch, 'launch'), (continuation, 'next'), (launcher, 'launcher'),
    )):
        return []
    if (decoded[continuation]['status'] != 'matched' or not _launcher_abi(net, proj, decoded[launcher], console.big_endian)
            or not all(_callback_contract(net, store, proj, decoded[address], site['owner'], owner, console.big_endian)
                       for address in (launch, continuation))):
        return []
    return [f'/* decompdecomp project nested launcher: {hashlib.sha256(site[0].encode()).hexdigest()} */']


def variants(source, part, name, header, callees):
    facts = set(_FACT.findall(callees))
    if not facts:
        return []
    site = _site(source, part)
    if not site or hashlib.sha256(site[0].encode()).hexdigest() not in facts:
        return []
    owner, inner, settings, launcher, launch, continuation = (
        site[key] for key in ('owner', 'inner', 'settings', 'launcher', 'launch', 'next')
    )
    root_type, inner_type, settings_type = (f'Repair{kind}_{name}' for kind in ('Owner', 'Inner', 'Settings'))
    start, _ = find(source, name)
    head = part.clean[:start]
    declarations = (
        (rf'^extern void \*{owner};', owner, f'extern {root_type} *{owner};'),
        (rf'^extern void \*{inner};', inner, f'extern {inner_type} *{inner};'),
        (rf'^extern M2C_UNK {settings};', settings, f'extern {settings_type} {settings};'),
        (rf'^M2C_UNK {launcher}\(M2C_UNK \*, M2C_UNK, M2C_UNK, void \*\*\);', launcher,
         f'void *{launcher}(void (*)(void), u32, s32);'),
        (rf'^extern M2C_UNK {launch};', launch, f'void {launch}(void);'),
        (rf'^extern M2C_UNK {continuation};', continuation, f'void {continuation}(void);'),
    )
    common = _blank(header)
    if any(re.search(rf'\b{tag}\b', part.clean + common) for tag in (root_type, inner_type, settings_type)):
        return []
    edits = []
    for pattern, symbol, replacement in declarations:
        matches = list(re.finditer(pattern, head, re.M))
        reference = re.compile(rf'\b{symbol}\b')
        if len(matches) != 1 or reference.search(common) or len(reference.findall(head)) != 1:
            return []
        edits.append((*matches[0].span(), replacement))
    settings_fields = {offset: ('s16', 2) for offset in (0, 0x58, 0x5A, 0x5C)}
    inner_fields = {0x74: ('s16', 2), 0x16A: ('u16', 2)}
    outer_fields = {
        0: ('void *', 4), 0xC: (inner_type + ' *', 4), 0x22: ('s16', 2),
        0x64: ('f32', 4), 0x74: ('s16', 2), 0x80: ('s16', 2), 0x120: (settings_type + ' *', 4),
        0x124: ('f32', 4), 0x128: ('f32', 4), 0x12C: ('f32', 4), 0x158: ('u16', 2),
    }
    records = (record_view._record(settings_type, settings_fields) + record_view._record(inner_type, inner_fields)
               + record_view._record(root_type, outer_fields).replace('void *m0;', 'void (*m0)(void);'))
    body = (
        f'{{\n    {inner} = {owner}->mC;\n    {owner}->m74 = {inner}->m74;\n'
        f'    {launcher}({launch}, {site["key"]}, {site["flag"]});\n'
        f'    {owner}->m22 = 1;\n    {owner}->m64 = 0.0f;\n    {owner}->m120 = &{settings};\n'
        f'    {owner}->m128 = 0.0f;\n    {owner}->m12C = 0.0f;\n    {owner}->m124 = 1.0f;\n'
        f'    {owner}->m80 = 0;\n    {settings}.m0 = 3;\n    {settings}.m58 = 8;\n'
        f'    {settings}.m5A = 8;\n    {settings}.m5C = 6;\n'
        f'    {owner}->m158 = {inner}->m16A;\n    {owner}->m0 = {continuation};\n}}'
    )
    first = min(at for at, _, _ in edits)
    edits = [(at, end, (records if at == first else '') + text) for at, end, text in edits]
    return [(FAMILY, edit(source, [*edits, (part.opening, part.opening + site.end(), body)]))]
