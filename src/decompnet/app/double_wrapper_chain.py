"""Recover a straight five-double wrapper with three linked, matched calls."""
import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..repairs._registry import RunError
from ..rom.match import R_MIPS_26
from . import library_registry, xref_evidence
from .callback_symbol_evidence import _offset
from .four_double_wrapper import _matched_abi
from .sdk_nested_formatter import _relocations

FAMILY = 'matched_double_wrapper_chain'
_HOIST = 'uninit_declaration_hoist'
_FACT = re.compile(r'^/\* decompdecomp double wrapper chain: ([0-9a-f]{64}) \*/$', re.M)
_BODY = re.compile(
    rf'\s*void\s+{IDENT}\s*\(\s*f64\s+(?P<a>{IDENT})\s*,\s*f64\s+(?P<b>{IDENT})\s*,'
    rf'\s*f64\s+(?P<phantom>{IDENT})\s*,\s*f64\s+(?P<c>{IDENT})\s*,\s*f64\s+(?P<d>{IDENT})\s*,'
    rf'\s*f64\s+(?P<e>{IDENT})\s*\)\s*\{{\s*f32\s+(?P<low>{IDENT})\s*;\s*f32\s+(?P<high>{IDENT})\s*;'
    rf'\s*f64\s+(?P<value>{IDENT})\s*;\s*f64\s+(?P<mag>{IDENT})\s*;'
    rf'\s*(?P=phantom)\s*=\s*(?P=b)\s*;\s*(?P=value)\s*=\s*(?P<first>{IDENT})\s*'
    r'\(\s*(?P=a)\s*,\s*(?P=d)\s*,\s*0\.0\s*,\s*\(f32\)\s*(?P=c)\s*\)\s*;'
    r'\s*(?P=high)\s*=\s*0\.0\s*;\s*(?P=low)\s*=\s*M2C_BITWISE\(\s*f32\s*,\s*(?P=value)\s*\)\s*;'
    r'\s*if\s*\(\s*(?P=d)\s*<\s*0\.0\s*\)\s*\{\s*(?P=mag)\s*=\s*-(?P=d)\s*;\s*\}\s*'
    r'else\s*\{\s*(?P=mag)\s*=\s*(?P=d)\s*;\s*\}\s*'
    rf'(?P<third>{IDENT})\(\s*(?P=phantom)\s*,\s*(?P=e)\s*,\s*0\.0\s*,\s*(?P<second>{IDENT})\s*'
    r'\(\s*(?P=mag)\s*,\s*M2C_BITWISE\(\s*f64\s*,\s*(?P=high)\s*\)\s*\)\s*\)\s*;\s*\}\s*',
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    body = _BODY.fullmatch(clean, *span)
    if not body or len({body[key] for key in ('a', 'b', 'phantom', 'c', 'd', 'e', 'low', 'high', 'value', 'mag')}) != 10:
        return None
    names = [body[key] for key in ('first', 'second', 'third')]
    if len(set(names)) != 3 or name in names:
        return None
    declarations = []
    for callee, params in zip(names, (r'\s*', r'\s*f64\s*,\s*f64\s*', r'\s*')):
        hits = list(re.finditer(
            rf'^[ \t]*(?:extern[ \t]+)?f64[ \t]+{re.escape(callee)}\s*\((?P<params>{params})\)\s*;',
            clean[:span[0]], re.M,
        ))
        if len(hits) != 1:
            return None
        declarations.append(hits[0].span('params'))
    return body, names, declarations


def _linked(fn):
    raw = dict(fn).get('target')
    if not raw or len(raw) != 38 * 4:
        return None
    code = words_of(raw, True)
    # Frame setup, incoming doubles two and four; first call gets the third
    # incoming double in the outgoing stack pair, completed in its delay slot.
    start = [0x27BDFFD0, 0xC7A50040, 0xC7A40044, 0xE7AF0038, 0xE7AE003C, 0xC7AE004C,
             0xC7AF0048, 0xAFBF001C, 0xE7A50010]
    # Spill the first return pair and use a conditional negation of incoming
    # double four for the next call's first argument.
    middle = [0xE7A40014, 0xC7AF0048, 0xC7AE004C, 0x44803800, 0x44803000, 0xE7A10020,
              0x4626703C, 0xE7A00024, 0x45000003, 0, 0x10000002, 0x46207307, 0x46207306,
              0xC7AF0020, 0xC7AE0024]
    # Reload incoming doubles two and five; pass the second result as the
    # third pair and leave the final result untouched in f0/f1 on return.
    final_call = [0, 0xC7AD0038, 0xC7AC003C, 0xC7AF0050, 0xC7AE0054, 0xE7A10010]
    tail = [0xE7A00014, 0x8FBF001C, 0x27BD0030, 0x03E00008, 0]
    if (list(code[:9]) != start or list(code[10:25]) != middle
            or list(code[26:32]) != final_call or list(code[33:]) != tail):
        return None
    calls = (9, 25, 32)
    if any(code[i] >> 26 != JAL for i in calls):
        return None
    addresses = tuple(jump_target(code[i], fn['vram'] + i * 4) for i in calls)
    if len(set(addresses)) != 3 or _relocations(fn) != {(i * 4, R_MIPS_26): address for i, address in zip(calls, addresses)}:
        return None
    return addresses


def _caller_passes_and_consumes(row, address):
    raw = row['target']
    if not raw or len(raw) % 4 or not 31 * 4 <= len(raw) <= 2048:
        return False
    words = words_of(raw, True)
    if (words[23] >> 26 != JAL or jump_target(words[23], row['vram'] + 92) != address
            or _relocations(row).get((92, R_MIPS_26)) != address):
        return False
    # A straight-line entry fills the three stack pairs at 0x10 through
    # 0x24, then reads the return as a double before any other transfer.
    return (
        list(words[:10]) == [0x27BDFF80, 0xAFBF003C, 0xE7B70030, 0xE7B60034, 0xE7B50028,
                             0xE7B4002C, 0x8C820004, 0x44876000, 0xC4460004, 0xC4440014]
        and list(words[10:18]) == [0x46003221, 0xE7A80014, 0xE7A90010, 0xC48A01DC, 0xC48B01D8,
                                   0xE7AA001C, 0xE7AB0018, 0x460023A1]
        and words[18] >> 16 == 0xC484 and words[19] >> 16 == 0xC485
        and _offset(words[18]) == _offset(words[19]) + 4
        and list(words[20:23]) == [0x44866800, 0xAFA40080, 0xE7A40024]
        and list(words[24:31]) == [0xE7A50020, 0x8FA40080, 0x44808800, 0xC48302C0,
                                   0xC48202C4, 0x44808000, 0x4620103C]
    )


def _caller_evidence(net, proj, fn):
    if not hasattr(net, 'xrefs') or dict(fn).get('rom_offset') is None:
        return False
    refs = net.xrefs(proj, fn)
    callers = sorted(refs.get('called_by', {}).get(fn['vram'], ()))[:8]
    for address in callers:
        row = xref_evidence.row(net, proj, refs, address)
        if (row and row['rom_offset'] is not None
                and row['rom_offset'] - row['vram'] == fn['rom_offset'] - fn['vram']
                and _caller_passes_and_consumes(row, fn['vram'])):
            return True
    return False


def evidence(net, store, proj, console, fn, source):
    if not console.big_endian:
        return []
    site = _site(source, fn['name'])
    calls = _linked(fn) if site else None
    if not calls:
        return []
    _, names, _ = site
    rows = store.all(
        'SELECT name,vram,status,matched_source FROM functions WHERE project_id=? AND vram IN (?,?,?) '
        'AND gone_mark IS NULL LIMIT 4', proj['id'], *calls,
    )
    by_address = {row['vram']: row for row in rows}
    if len(rows) != 3 or set(by_address) != set(calls):
        return []
    for address, name, count in zip(calls, names, (3, 2, 3)):
        row = by_address[address]
        if row['name'] != name or row['status'] != 'matched' or not _matched_abi(row, count):
            return []
    if not _caller_evidence(net, proj, fn):
        return []
    return [f'/* decompdecomp double wrapper chain: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header='', callees=''):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    site = _site(source, name)
    if not site:
        return []
    body, _, declarations = site
    a, b, c, d, e = (body[key] for key in ('a', 'b', 'c', 'd', 'e'))
    first, second, third = (body[key] for key in ('first', 'second', 'third'))
    value, mag = body['value'], body['mag']
    replacement = (
        f'f64 {name}(f64 {a}, f64 {b}, f64 {c}, f64 {d}, f64 {e}) {{\n'
        f'    f64 {value} = {first}({a}, {d}, {c});\n'
        f'    f64 {mag};\n'
        f'    if ({d} < 0.0) {mag} = -{d};\n'
        f'    else {mag} = {d};\n'
        f'    return {third}({b}, {e}, {second}({mag}, {value}));\n'
        '}'
    )
    child = edit(source, [(*body.span(), replacement), (*declarations[0], 'f64, f64, f64'),
                          (*declarations[2], 'f64, f64, f64')])
    try:
        candidates = library_registry.run_rule(_HOIST, source=child, name=name)
    except RunError:
        return [(FAMILY, child)]
    if len(candidates) == 1 and candidates[0][0] == _HOIST:
        return [(FAMILY, candidates[0][1])]
    return [(FAMILY, child)]
