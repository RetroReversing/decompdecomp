"""Recover an incoming byte pointer when a linked overlay loop widens it to halfwords."""
import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from . import xref_evidence
from .callback_symbol_evidence import _offset, _word
from .sdk_nested_formatter import _relocations

FAMILY = 'overlay_widening_copy'
_FACT = re.compile(r'^/\* decompdecomp overlay widening copy: ([0-9a-f]{64}) ([1-9][0-9]?) \*/$', re.M)
_ZERO_FILL = re.compile(
    rf'\s*void\s+{IDENT}\s*\(\s*void\s*\)\s*\{{\s*M2C_UNK\s*\*\s*(?P<local>{IDENT})\s*;\s*'
    rf'for\s*\(\s*(?P=local)\s*=\s*&(?P<start>{IDENT})\s*;\s*;\s*\)\s*\{{\s*'
    rf'\(s8\s*\*\)\s*(?P=local)\s*\+=\s*(?:2|0x2)\s*;\s*'
    rf'M2C_FIELD\(\s*(?P=local)\s*,\s*s16\s*\*\s*,\s*-(?:2|0x2)\s*\)\s*=\s*0\s*;\s*'
    rf'if\s*\(\s*\(u32\)\s*(?P=local)\s*>=\s*\(u32\)\s*&(?P<bound>{IDENT})\s*\)\s*break\s*;\s*\}}\s*\}}\s*',
)


def without_facts(text):
    return _FACT.sub('', text)


def _source_site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    loop = _ZERO_FILL.fullmatch(clean[slice(*span)])
    if not loop or loop['start'] == loop['bound']:
        return None
    declaration = re.compile(rf'\bextern\s+M2C_UNK\s+{re.escape(loop["bound"])}\s*;')
    matches = list(declaration.finditer(clean, 0, span[0]))
    if len(matches) != 1:
        return None
    return span, matches[0].span(), loop['start'], loop['bound']


def _loop(fn, big_endian):
    raw = dict(fn).get('target')
    if not raw or len(raw) != 44:
        return None
    words = words_of(raw, big_endian)
    high, start, limit, load = words[:4]
    high_reg = high >> 16 & 31
    cursor = start >> 16 & 31
    end = limit >> 16 & 31
    value = load >> 16 & 31
    test = words[5] >> 11 & 31
    if not {high_reg, cursor, end, value, test} <= {1, 2, 3, 5, 6, 7, *range(8, 16), 24, 25}:
        return None
    if len({cursor, end, value, test}) != 4:
        return None
    span = _offset(limit)
    if high >> 21 != 15 << 5 or not 2 <= span <= 64 or span % 2:
        return None
    address = (((high & 0xffff) << 16) + _offset(start)) & 0xffffffff
    if address & 1 or address < 0x80000000 or address + span >= 0xa0000000:
        return None
    expected = (
        _word(9, high_reg, cursor, _offset(start)),
        _word(9, cursor, end, span),
        _word(36, 4, value, 0),
        _word(9, cursor, cursor, 2),
        (cursor << 21) | (end << 16) | (test << 11) | 43,
        _word(9, 4, 4, 1),
        _word(5, test, 0, -5),
        _word(41, cursor, value, -2),
        JR_RA,
        0,
    )
    if tuple(words[1:]) != expected:
        return None
    relocations = _relocations(fn)
    names = {(0, R_MIPS_HI16): address, (4, R_MIPS_LO16): address}
    if fn['relocs'] not in (None, '', '[]') and relocations != names:
        return None
    return address, span // 2


def _loads_input(caller, target, big_endian):
    code = caller['target']
    if not code or len(code) % 4 or len(code) > 2048:
        return False
    words = words_of(code, big_endian)
    for (offset, kind), address in _relocations(caller).items():
        at = offset // 4
        if (kind != R_MIPS_26 or address != target or offset % 4 or not 3 <= at < len(words) - 1
                or words[at] >> 26 != JAL or jump_target(words[at], caller['vram'] + offset) != target):
            continue
        # An ordinary record pointer comes from a frame slot, then its field
        # supplies a0 directly. Follow the call delay slot as part of the setup.
        base = words[at - 1] >> 21 & 31
        if (base not in (0, 4, 29, 31) and words[at - 1] >> 16 == (35 << 10 | base << 5 | 4)
                and _offset(words[at - 1]) % 4 == 0 and words[at - 2] == words[at + 1] == 0
                and words[at - 3] >> 16 == (35 << 10 | 29 << 5 | base)):
            flow = Flow(words, {}, caller['vram'])
            inputs = flow.calls.get(at, {})
            loaded = flow.loads.get(at - 1)
            if (loaded and inputs.get(0) == ('load', *loaded)
                    and all(set(flow.paths.get(i, ())) == {i - 1} for i in range(at - 2, at + 1))):
                return True
    return False


def evidence(net, proj, console, fn, source):
    if not hasattr(net, 'xrefs') or dict(fn).get('rom_offset') is None:
        return []
    site = _source_site(source, fn['name'])
    target = _loop(fn, console.big_endian) if site else None
    if not target:
        return []
    address, count = target
    _, _, wrong_start, destination = site
    symbols = net.symbols(proj['id'])
    wrong_address = symbols.resolve(wrong_start)
    if wrong_address is None or wrong_address == address or symbols.resolve(destination) != address:
        return []
    refs = net.xrefs(proj, fn)
    callers = sorted(refs.get('called_by', {}).get(fn['vram'], ()))[:8]
    for vram in callers:
        caller = xref_evidence.row(net, proj, refs, vram)
        if (caller and caller['rom_offset'] is not None
                and caller['rom_offset'] - caller['vram'] == fn['rom_offset'] - fn['vram']
                and _loads_input(caller, fn['vram'], console.big_endian)):
            return [f'/* decompdecomp overlay widening copy: {hashlib.sha256(source.encode()).hexdigest()} {count} */']
    return []


def variants(source, name, header='', callees=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    counts = {int(count) for anchor, count in _FACT.findall(callees) if anchor == digest}
    if len(counts) != 1:
        return []
    count = counts.pop()
    site = _source_site(source, name)
    if not site or not 1 <= count <= 32:
        return []
    span, declaration, _, destination = site
    header_clean = _blank(header)
    outside = _blank(source[:span[0]] + source[span[1]:]) + header_clean
    if re.search(rf'\b{re.escape(name)}\s*\(', outside):
        return []
    if re.search(rf'\b{re.escape(destination)}\b\s*(?:\[|;)', header_clean):
        return []
    replacement = (
        f'void {name}(const u8 *source) {{\n'
        f'    u16 *destination = {destination};\n'
        f'    u16 *limit = destination + {count};\n\n'
        '    do {\n'
        '        u16 character = *source;\n'
        '        destination++;\n'
        '        source++;\n'
        '        destination[-1] = character;\n'
        '    } while (destination < limit);\n'
        '}'
    )
    return [(FAMILY, edit(source, [
        (*declaration, f'extern u16 {destination}[{count}];'),
        (*span, replacement),
    ]))]
