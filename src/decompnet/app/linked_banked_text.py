"""Recover a fixed-alpha text record with a linked one-conversion SDK format."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from .callback_symbol_evidence import _link_pair, _offset, _word
from .sdk_nested_formatter import _relocations
from .sdk_nested_forward import _verified_sdk, ordinary_source

FAMILY = 'linked_banked_text_format'
_FACT = re.compile(r'^/\* decompdecomp banked text format: ([a-f0-9]{64}) \*/$', re.M)
_DECLS = re.compile(
    rf'extern u8 (?P<bank>{IDENT});\s*extern s16 (?P<count>{IDENT})\[\];\s*int strlen\(char \*{IDENT}\);\s*'
    rf'M2C_UNK sprintf\(s32, M2C_UNK \*, s8 \*, s16\);\s*extern M2C_UNK (?P<table>{IDENT});\s*'
    rf'extern s32 (?P<cursor>{IDENT});\s*',
)
_PARAMS = (
    rf'void {{name}}\(s8 \*(?P<text>{IDENT}), s32 (?P<x>{IDENT}), s32 (?P<y>{IDENT}), '
    rf's16 (?P<layer>{IDENT}), s16 (?P<color>{IDENT})\)\s*'
)
_BODY = (
    r'\{{'
    rf'\s*s16 \*(?P<counter>{IDENT});\s*void \*(?P<entry>{IDENT});\s*'
    r'(?P=entry) = \({bank} \* 0x1400\) \+ \(\(u16\) {count}\[{bank}\] \* 0x14\) \+ \(s8 \*\)&{table};\s*'
    r'M2C_FIELD\((?P=entry), s32 \*, 0\) = \(s32\) {cursor};\s*'
    r'M2C_FIELD\((?P=entry), s32 \*, 4\) = (?P=x);\s*'
    r'M2C_FIELD\((?P=entry), s32 \*, 8\) = (?P=y);\s*'
    r'M2C_FIELD\((?P=entry), s16 \*, 0xC\) = (?P=layer);\s*'
    r'M2C_FIELD\((?P=entry), s16 \*, 0x10\) = 0xFF;\s*'
    r'M2C_FIELD\((?P=entry), s16 \*, 0xE\) = (?P=color);\s*'
    r'sprintf\({cursor}, "%s", (?P=text), (?P=layer)\);\s*'
    r'{cursor} = {cursor} \+ strlen\((?P=text)\) \+ 1;\s*'
    r'(?P=counter) = &{count}\[{bank}\];\s*'
    r'\*(?P=counter) = \(u16\) \*(?P=counter) \+ 1;\s*\}}'
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span or _blank(source[span[1]:]).strip():
        return None
    # Strip recognized scaffolding and comments from the declaration check.
    decl = _DECLS.fullmatch(_blank(ordinary_source(source[:span[0]])).strip())
    if not decl:
        return None
    identifiers = {key: re.escape(value) for key, value in decl.groupdict().items()}
    sig = re.fullmatch(_PARAMS.format(name=re.escape(name)) + _BODY.format(**identifiers), source[slice(*span)].rstrip())
    if not sig or len({name, 'sprintf', 'strlen', *decl.groups(), *sig.groups()}) != 14:
        return None
    return decl.groupdict() | sig.groupdict()


def _linked_load(words, relocs, high, low, op):
    upper, load = words[high], words[low]
    address = relocs.get((4 * high, R_MIPS_HI16))
    if (upper >> 26 != 15 or load >> 26 != op or address is None
            or relocs.get((4 * low, R_MIPS_LO16)) != address
            or (((upper & 0xFFFF) << 16) + _offset(load)) & 0xFFFFFFFF != address):
        return None
    return address


def _calls(words, relocs, pc, indices):
    result = []
    for index in indices:
        addr = jump_target(words[index], pc + 4 * index)
        if words[index] >> 26 != JAL or relocs.get((4 * index, R_MIPS_26)) != addr:
            return []
        result.append(addr)
    return result


def _alu(op, left, right, dest, shift=0):
    return (left << 21) | (right << 16) | (dest << 11) | (shift << 6) | op


def _linked(fn):
    words = words_of(fn['target'] or b'', True)
    if len(words) != 63:
        return None
    relocs = _relocations(fn)
    bank = _linked_load(words, relocs, 0, 1, 0x24)
    count = _linked_load(words, relocs, 2, 5, 0x25)
    table = _link_pair(words, relocs, 15, 17)
    cursor = _link_pair(words, relocs, 9, 12)
    fmt = _link_pair(words, relocs, 39, 41)
    calls = _calls(words, relocs, fn['vram'], (40, 43))
    if not all((bank, count, table, cursor, fmt, calls)) or fmt[0] != 5:
        return None
    if _link_pair(words, relocs, 45, 46) != (4, cursor[1]):
        return None
    if _linked_load(words, relocs, 48, 52, 0x24) != bank or _link_pair(words, relocs, 53, 54) != (13, count):
        return None
    # Word stores for the cursor and coordinates, halfword stores for the
    # layer, color, and opaque alpha. The delay slot completes the format.
    checks = {
        1: _word(0x24, 3, 3, _offset(words[1])),
        3: _alu(0, 0, 3, 24, 1),
        4: _alu(0x21, 25, 24, 25),
        5: _word(0x25, 25, 25, _offset(words[5])),
        6: _word(9, 29, 29, -0x18),
        7: _alu(0, 0, 3, 15, 2),
        8: _alu(0, 0, 25, 9, 2),
        10: _alu(0x21, 15, 3, 15),
        11: _alu(0x21, 9, 25, 9),
        13: _alu(0, 0, 9, 9, 2),
        14: _alu(0, 0, 15, 15, 10),
        16: _word(0x23, cursor[0], 12, 0),
        18: _alu(0x21, 15, 9, 10),
        20: _word(0x2b, 29, 4, 0x18),
        21: _word(0x2b, 29, 5, 0x1C),
        22: _word(0x2b, 29, 6, 0x20),
        24: _alu(0x21, 10, table[0], 2),
        25: _word(0x2b, 2, 12, 0),
        26: _word(0x23, 29, 13, 0x1C),
        27: _alu(0x25, 7, 0, 14),
        28: _alu(0x25, 14, 0, 7),
        29: _word(0x2b, 2, 13, 4),
        30: _word(0x23, 29, 14, 0x20),
        31: _word(0x29, 2, 7, 0xC),
        32: _word(0x2b, 2, 14, 8),
        33: _word(0x21, 29, 24, 0x2A),
        34: _word(9, 0, 25, 255),
        35: _word(0x29, 2, 25, 0x10),
        36: _word(0x29, 2, 24, 0xE),
        37: _word(0x23, 29, 6, 0x18),
        38: _word(0x23, cursor[0], 4, 0),
        42: _word(0x23, 29, 4, 0x18),
        44: 0,
        47: _word(0x23, 4, 15, 0),
        49: _alu(0x21, 15, 2, 9),
        50: _word(9, 9, 10, 1),
        51: _word(0x2b, 4, 10, 0),
        52: _word(0x24, 11, 11, _offset(words[52])),
        55: _alu(0, 0, 11, 12, 1),
        56: _alu(0x21, 12, 13, 3),
        57: _word(0x25, 3, 14, 0),
        59: _word(9, 14, 24, 1),
        60: _word(0x29, 3, 24, 0),
    }
    if any(words[index] != word for index, word in checks.items()):
        return None
    links = bank, count, table[1], cursor[1], fmt[1], *calls
    return links if len(set(links)) == len(links) else None


def evidence(net, store, proj, cfg, console, fn, source):
    from ..network import NetworkError

    if not console.big_endian or not all(hasattr(net, key) for key in ('reader', 'symbols')):
        return []
    site = _site(source, fn['name'])
    links = _linked(fn) if site else None
    if not links:
        return []
    *globals_, literal, formatter, length = links
    symbols = net.symbols(proj['id'])
    if tuple(symbols.resolve(site[key]) for key in ('bank', 'count', 'table', 'cursor')) != tuple(globals_):
        return []
    try:
        if net.reader(proj, fn)(literal, 3) != b'%s\0':
            return []
    except (NetworkError, OSError, ValueError, KeyError):
        return []
    rows = store.all(
        'SELECT name,vram,status,size,target,relocs,meta,matched_source,rom_offset,unit '
        'FROM functions WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?) LIMIT 3',
        proj['id'], formatter, length,
    )
    by_address = {row['vram']: row for row in rows}
    if len(rows) != 2 or set(by_address) != {formatter, length}:
        return []
    sdk, strlen = by_address[formatter], by_address[length]
    if (sdk['name'] != 'sprintf' or not _verified_sdk(proj, cfg, sdk, 'sprintf')
            or strlen['name'] != 'strlen' or strlen['status'] != 'matched'):
        return []
    return [f'/* decompdecomp banked text format: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header, callees):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    site = _site(source, name)
    if not site:
        return []
    record = f'RepairTextRecord_{site["table"]}'
    names = {'sprintf', 'strlen', record, *(site[key] for key in ('bank', 'count', 'table', 'cursor'))}
    if names.intersection(re.findall(IDENT, _blank(header))):
        return []
    child = """typedef struct {{
    char *text;
    s32 x, y;
    u16 layer;
    s16 color;
    u16 alpha;
}} {record};

extern u8 {bank};
extern u16 {count}[];
extern char *{cursor};
int sprintf(char *, const char *, ...);
unsigned int strlen(const char *);
extern {record} {table}[][256];

void {name}(const char *{text}, s32 {x}, s32 {y}, u16 {layer}, s16 {color}) {{
    {record} *{entry} = &{table}[{bank}][{count}[{bank}]];

    {entry}->text = {cursor};
    {entry}->x = {x};
    {entry}->y = {y};
    {entry}->layer = {layer};
    {entry}->color = {color};
    {entry}->alpha = 0xFF;
    sprintf({cursor}, "%s", {text});
    {cursor} += strlen({text}) + 1;
    {count}[{bank}] += 1;
}}
""".format(name=name, record=record, **site)
    return [(FAMILY, child)]
