"""Recover two bounded halfword clears from a linked, rotated IDO unroll."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from .callback_symbol_evidence import _link_pair, _word
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_halfword_bank_clear'
_FACT = re.compile(
    rf'^/\* decompdecomp linked halfword bank clear: ([0-9a-f]{{64}}) ({IDENT}) ({IDENT}) ([1-9][0-9]?) \*/$', re.M
)
_LOOP = re.compile(
    rf'^(?P<lead>[ \t]+)(?P<first>{IDENT}) = &(?P<start>{IDENT});\s*'
    rf'(?P<second>{IDENT}) = &(?P<other>{IDENT});\s*(?P<label>{IDENT}):\s*\{{\s*'
    r'(?P=first) \+= 2;\s*'
    + ''.join(
        rf'M2C_FIELD\((?P=second), s16 \*, {offset}\) = 0;\s*'
        rf'M2C_FIELD\((?P=first), s16 \*, {offset - 8}\) = 0;\s*'
        for offset in (2, 4, 6)
    )
    + r'(?P=second) \+= 8;\s*M2C_FIELD\((?P=second), s16 \*, -8\) = 0;\s*'
    rf'M2C_FIELD\((?P=first), s16 \*, -8\) = 0;\s*\}}\s*'
    rf'if \((?P=first) != &(?P<limit>{IDENT})\) goto (?P=label);',
    re.M,
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if span is None:
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    loops = list(_LOOP.finditer(clean, opening, span[1]))
    if len(loops) != 1 or opening < 0:
        return None
    loop = loops[0]
    symbols = (loop['start'], loop['other'], loop['limit'])
    cursors = (loop['first'], loop['second'])
    if len(set(symbols + cursors + (loop['label'],))) != 6:
        return None
    body = clean[opening:loop.start()] + clean[loop.end():span[1]]
    locals_ = []
    declarations = {}
    for cursor in cursors:
        ref = rf'\b{re.escape(cursor)}\b'
        decls = list(re.finditer(rf'(?m)^[ \t]+M2C_UNK \*{re.escape(cursor)};[^\n]*\n',
                                clean[:loop.start()]))
        if (len(decls) != 1 or decls[0].start() <= opening or len(re.findall(ref, body)) != 1
                or not re.fullmatch(r'\s*(?:M2C_UNK \*\w+;\s*)+', clean[opening + 1:decls[0].end()])):
            return None
        locals_.append(decls[0].span())
    if any(re.search(rf'\b{re.escape(symbol)}\b', body) for symbol in (*symbols, loop['label'])):
        return None
    for symbol in symbols:
        decls = list(re.finditer(rf'\bextern M2C_UNK {re.escape(symbol)};', clean[:opening]))
        if len(decls) != 1 or len(re.findall(rf'\b{re.escape(symbol)}\b', clean)) != 2:
            return None
        declarations[symbol] = decls[0].span()
    return loop, locals_, declarations


def _native_loop(fn, big_endian):
    words = words_of(fn['target'] or b'', big_endian)
    relocs = _relocations(fn)
    matches = []
    for at in range(8, len(words) - 10):
        first = (words[at] >> 16) & 31
        second = (words[at + 7] >> 16) & 31
        limit = (words[at + 9] >> 16) & 31
        registers = {first, second, limit}
        if len(registers) != 3 or not registers <= {1, *range(2, 16), 24, 25}:
            continue
        expected = [_word(9, first, first, 8)]
        for offset in (2, 4, 6):
            expected.extend((_word(41, second, 0, offset), _word(41, first, 0, offset - 8)))
        expected.extend((_word(9, second, second, 8), _word(41, second, 0, -8),
                         _word(5, first, limit, -10), _word(41, first, 0, -8)))
        if list(words[at:at + 11]) != expected:
            continue
        pairs = [_link_pair(words, relocs, at + high, at + low) for high, low in ((-8, -1), (-7, -2), (-6, -3))]
        if any(pair is None for pair in pairs):
            continue
        if [pair[0] for pair in pairs] == [second, first, limit]:
            matches.append((at, tuple(pair[1] for pair in pairs)))
    if len(matches) != 1:
        return None
    at, addresses = matches[0]
    flow = Flow(words, {}, fn['vram'])
    # Enter through the linked setup, or through the backedge's delay slot.
    for i in range(at - 7, at + 10):
        parents = {i - 1, at + 9} if i == at else {i - 1}
        if set(flow.paths.get(i, ())) != parents:
            return None
    if flow.paths.get(at + 10):  # A delay-slot instruction cannot be a direct branch target.
        return None
    return addresses


def _covers_bank(symbols, start, size):
    end = start + size
    while start < end:
        symbol = symbols.by_addr.get(start)
        if symbol is None or symbol.kind != 'bss' or symbol.size <= 0 or symbol.size % 2:
            return False
        start += symbol.size
    return start == end


def evidence(net, proj, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    native = _native_loop(fn, console.big_endian)
    if not native:
        return []
    second, first, limit = native
    size = limit - first
    if not 8 <= size <= 128 or size % 8 or (first | second) & 1 or abs(first - second) < size:
        return []
    symbols = net.symbols(proj['id'])
    source_names = {symbols.resolve(name): name for name in site[2]}
    if set(source_names) != {first, second, limit}:
        return []
    if not all(_covers_bank(symbols, address, size) for address in (first, second)):
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    return [f'/* decompdecomp linked halfword bank clear: {digest} {source_names[second]} {source_names[first]} {size // 2} */']


def variants(source, name, header='', callees=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    facts = [(second, first, int(count)) for key, second, first, count in _FACT.findall(callees) if key == digest]
    if len(facts) != 1 or not (site := _site(source, name)):
        return []
    loop, locals_, declarations = site
    second, first, count = facts[0]
    if first == second or not {first, second} <= declarations.keys() or not 4 <= count <= 64 or count % 4:
        return []
    if any(re.search(rf'\b{re.escape(symbol)}\b', _blank(header)) for symbol in (first, second)):
        return []
    # Reuse a cursor name now that its pointer declaration and all uses are gone.
    index = loop['first']
    lead = loop['lead']
    replacement = (
        f'{lead}for ({index} = 0; {index} < {count}; {index}++) {{\n'
        f'{lead}    {second}[{index}] = 0;\n'
        f'{lead}    {first}[{index}] = 0;\n'
        f'{lead}}}'
    )
    edits = [(*locals_[0], f'{lead}s32 {index};\n'), (*locals_[1], ''), (*loop.span(), replacement)]
    edits.extend((*bounds, f'extern u16 {symbol}[{count}];') for symbol, bounds in declarations.items()
                 if symbol in (first, second))
    return [(FAMILY, edit(source, edits))]
