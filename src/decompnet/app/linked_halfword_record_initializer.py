"""Restore a missing halfword initializer when the linked loop proves the layout."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_LO16
from .callback_symbol_evidence import _link_pair, _offset, _word
from .linked_halfword_bank_clear import _covers_bank
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_halfword_record_initializer'
_PAIR = r'[0-9]{1,2}:-?[0-9]{1,5}'
_FACT = re.compile(
    rf'^/\* decompdecomp linked halfword records: ([0-9a-f]{{64}}) ({IDENT}) '
    rf'([1-9][0-9]?) ([1-9][0-9]?) ({_PAIR}(?:,{_PAIR}){{1,11}}) \*/$', re.M
)
_LOOP = re.compile(
    rf'^(?P<lead>[ \t]+)(?P<cursor>{IDENT}) = \(s16 \*\) &(?P<head>{IDENT});\s*'
    rf'do\s*\{{\s*\}}\s*while \((?P=cursor) != \(s16 \*\) &(?P<tail>{IDENT})\);',
    re.M,
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    if not (span := find(source, name)):
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    loops = list(_LOOP.finditer(clean, opening, span[1]))
    if len(loops) != 1 or opening < 0:
        return None
    loop = loops[0]
    declarations = {}
    for symbol in (loop['head'], loop['tail']):
        decls = list(re.finditer(rf'\bextern M2C_UNK {re.escape(symbol)};', clean[:opening]))
        if len(decls) != 1 or len(re.findall(rf'\b{re.escape(symbol)}\b', clean)) != 2:
            return None
        declarations[symbol] = decls[0].span()
    cursor = re.escape(loop['cursor'])
    locals_ = list(re.finditer(rf'(?m)^[ \t]+s16 \*{cursor};', clean[opening:loop.start()]))
    if len(locals_) != 1 or len(re.findall(rf'\b{cursor}\b', clean[slice(*span)])) != 3:
        return None
    local = opening + locals_[0].start(), opening + locals_[0].end()
    return loop, local, declarations


def _stores(words, at, stride):
    cursor = (words[at] >> 16) & 31
    if cursor not in range(2, 26) or words[at] != _word(9, cursor, cursor, stride):
        return None
    stores = []
    for i in range(at + 1, min(at + 13, len(words) - 1)):
        word = words[i]
        limit = (word >> 16) & 31
        if limit not in (0, cursor) and word == _word(5, cursor, limit, at - i - 1):
            stores.append(words[i + 1])
            if all(store >> 21 == (41 << 5 | cursor) for store in stores):
                offsets = [stride + _offset(store) for store in stores]
                if len(stores) >= 2 and len(set(offsets)) == len(stores) and all(
                        0 <= offset < stride and offset % 2 == 0 for offset in offsets):
                    return i, cursor, limit, [(offset // 2, store >> 16 & 31) for offset, store in zip(offsets, stores)]
            return None
        if word >> 21 != (41 << 5 | cursor):
            return None
        stores.append(word)
    return None


def _linked_preheader(words, relocs, at, registers):
    matches = {}
    for low in range(max(0, at - 8), at):
        if (low * 4, R_MIPS_LO16) not in relocs:
            continue
        for high in range(max(0, low - 5), low):
            pair = _link_pair(words, relocs, high, low)
            if pair and pair[0] in registers:
                reg, address = pair
                if reg in matches:
                    return None
                matches[reg] = (high, address)
    if matches.keys() != set(registers):
        return None
    return matches


def _native_loop(fn, big_endian):
    words = words_of(fn['target'] or b'', big_endian)
    relocs = _relocations(fn)
    results = []
    for at, word in enumerate(words):
        stride = _offset(word)
        if word >> 26 != 9 or not 4 <= stride <= 64 or stride % 2:
            continue
        shape = _stores(words, at, stride)
        if not shape:
            continue
        branch, cursor, limit, stores = shape
        if any(reg == cursor for _, reg in stores):
            continue
        links = _linked_preheader(words, relocs, at, (cursor, limit))
        if not links or any(at * 4 <= offset <= (branch + 1) * 4 for offset, _ in relocs):
            continue
        start, end = links[cursor][1], links[limit][1]
        span = end - start
        if start % 2 or not 2 * stride <= span <= 256 or span % stride:
            continue
        flow = Flow(words, {}, fn['vram'])
        linked_start = min(links[cursor][0], links[limit][0])
        if any(set(flow.paths.get(i, ())) != ({i - 1, branch} if i == at else {i - 1})
               for i in range(linked_start + 1, branch + 1)) or flow.paths.get(branch + 1):
            continue
        # The linked setup and all store operands must still hold at the first
        # entry and each backedge. The cursor is the only register the loop changes.
        values = flow.before[at] or {}
        if values.get(limit) != ('int', end) or flow.paths[at][at - 1].get(cursor) != ('int', start):
            continue
        if any(reg not in values or values[reg][0] != 'int' for _, reg in stores):
            continue
        writes = [(slot, (values[reg][1] & 0x7FFF) - (values[reg][1] & 0x8000)) for slot, reg in stores]
        results.append((start, end, stride // 2, writes))
    return results[0] if len(results) == 1 else None


def evidence(net, proj, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    native = _native_loop(fn, console.big_endian)
    if not native:
        return []
    start, end, fields, writes = native
    _, _, declarations = site
    symbols = net.symbols(proj['id'])
    by_address = {symbols.resolve(name): name for name in declarations}
    size = end - start
    if set(by_address) != {start, end} or not _covers_bank(symbols, start, size):
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    values = ','.join(f'{slot}:{value}' for slot, value in writes)
    return [f'/* decompdecomp linked halfword records: {digest} {by_address[start]} {size // (2 * fields)} {fields} {values} */']


def variants(source, name, header='', callees=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    facts = [(symbol, int(count), int(fields), pairs) for key, symbol, count, fields, pairs in _FACT.findall(callees)
             if key == digest]
    if len(facts) != 1 or not (site := _site(source, name)):
        return []
    loop, local, declarations = site
    symbol, count, fields, pairs = facts[0]
    writes = [tuple(map(int, pair.split(':'))) for pair in pairs.split(',')]
    if (symbol not in declarations or not 2 <= count or not 2 <= fields <= 32 or count * fields > 128
            or not all(slot < fields and -32768 <= value <= 32767 for slot, value in writes)):
        return []
    record = f'{symbol}_repair_record'
    if re.search(rf'\b(?:{re.escape(symbol)}|{re.escape(record)})\b', _blank(header)) or record in source:
        return []
    index, lead = loop['cursor'], loop['lead']
    initialization = ''.join(f'{lead}    {symbol}[{index}].fields[{slot}] = {value};\n'
                             for slot, value in writes)
    body = f'{lead}for ({index} = 0; {index} < {count}; {index}++) {{\n{initialization}{lead}}}'
    declaration = f'typedef struct {{ s16 fields[{fields}]; }} {record};\nextern {record} {symbol}[{count}];'
    return [(FAMILY, edit(source, [(*declarations[symbol], declaration), (*local, f'{lead}s32 {index};'),
                                  (*loop.span(), body)]))]
