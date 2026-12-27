"""Recover a lost pool advance and counter from a linked four-way ring fill."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from .callback_symbol_evidence import _link_pair, _offset, _word
from .linked_halfword_bank_clear import _covers_bank
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_pool_ring_progress'
_FACT = re.compile(r'^/\* decompdecomp linked pool ring progress: ([0-9a-f]{64}) ([1-9][0-9]{0,2}) ([1-9][0-9]{0,3}) \*/$', re.M)
_SLOT = r'\*\(int \*\)\s*\(\(char \*\)\s*&(?P=tail)\s*\+\s*0x0\)'
_LOOP = re.compile(
    rf'^(?P<lead>[ \t]+)(?P<tail>{IDENT}) = \(void \*\*\)\s*(?P<ring>{IDENT});\s*'
    rf'(?P<cursor>{IDENT}) = (?P<pool>{IDENT});\s*(?P<index>{IDENT}) = 0;\s*'
    r'do\s*\{\s*(?P<repeat>'
    rf'\*(?P=tail) = (?P=cursor);\s*{_SLOT}\s*=\s*\({_SLOT}\)\s*\+\s*4;\s*'
    r'){4}\}\s*while\s*\((?P=index) != (?P<count>0x[0-9A-Fa-f]{1,3}|[1-9][0-9]{0,2})\);',
    re.M,
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name, header=''):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    loops = list(_LOOP.finditer(clean, opening, span[1]))
    if len(loops) != 1 or opening < 0:
        return None
    loop = loops[0]
    if len({loop[k] for k in ('pool', 'ring', 'tail', 'cursor', 'index')}) != 5:
        return None
    signature = _blank(header) + clean[:opening]
    locals_ = clean[opening:loop.start()]
    if not all(re.search(rf'\bextern {kind}{re.escape(loop[field])}\s*{end};', signature) for field, kind, end in (
            ('pool', 'u8 ', r'\[\s*\]'), ('ring', 'u8 ', r'\[\s*\]'), ('tail', r'void \*\*', ''))):
        return None
    if not re.fullmatch(rf'\{{\s*u8 \*{re.escape(loop["cursor"])};\s*s32 {re.escape(loop["index"])};\s*', locals_):
        return None
    # The repaired locals only serve the ring fill. Preserve every other use of
    # the shared data pointers and surrounding sentinel assignments.
    if any(re.search(rf'\b{re.escape(loop[k])}\b', clean[loop.end():span[1]]) for k in ('cursor', 'index')):
        return None
    return loop


def _rt(word):
    return (word >> 16) & 31


def _move(dst, src):
    return (src << 21) | (dst << 11) | 0x25


def _native_loop(fn, big_endian):
    words = words_of(fn['target'] or b'', big_endian)
    if len(words) <= 33:
        return None
    relocs = _relocations(fn)
    pairs = [_link_pair(words, relocs, high, 5 - high) for high in range(3)]
    if any(pair is None for pair in pairs):
        return None
    (tail_reg, tail), (ring_reg, ring), (pool_reg, pool) = pairs
    cursor = (words[7] >> 11) & 31
    index = (words[8] >> 11) & 31
    limit = _rt(words[9])
    count, stride = _offset(words[9]), _offset(words[14])
    active = {tail_reg, ring_reg, pool_reg, cursor, index, limit}
    if len(active) != 6 or 0 in active or count % 4 or stride % 4 or not 4 <= count <= 256 or not 8 <= stride <= 1024:
        return None
    if list(words[6:10]) != [_word(43, tail_reg, ring_reg, 0), _move(cursor, pool_reg), _move(index, 0),
                            _word(9, 0, limit, count)]:
        return None
    first_ring = _rt(words[10])
    if first_ring in active | {0} or list(words[10:13]) != [
            _word(35, tail_reg, first_ring, 0), _word(9, index, index, 4), _word(43, first_ring, cursor, 0)]:
        return None
    for at in (13, 18, 23, 28):
        old, next_ = _rt(words[at]), _rt(words[at + 2])
        if {old, next_} & (active | {0}):
            return None
        expected = [_word(35, tail_reg, old, 0), _word(9, cursor, cursor, stride), _word(9, old, next_, 4)]
        if at == 28:
            expected.extend((_word(5, index, limit, -22), _word(43, tail_reg, next_, 0)))
        else:
            expected.extend((_word(43, tail_reg, next_, 0), _word(43, next_, cursor, 0)))
        if list(words[at:at + 5]) != expected:
            return None
    if any(24 <= offset < 132 for offset, _ in relocs):
        return None
    flow = Flow(words, {}, fn['vram'])
    if any(set(flow.paths.get(i, ())) != ({9, 31} if i == 10 else {i - 1})
           for i in range(1, 32)) or flow.paths.get(32):
        return None
    # A N64 freelist uses separate writable ranges for pool bytes, ring slots
    # and the published tail. The raw target proves their full extents.
    spans = sorted(((pool, pool + count * stride), (ring, ring + count * 4), (tail, tail + 4)))
    if (pool | ring | tail) & 3 or any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        return None
    return pool, ring, tail, count, stride


def evidence(net, proj, console, fn, source, header=''):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'], header)):
        return []
    native = _native_loop(fn, console.big_endian)
    if not native:
        return []
    pool, ring, tail, count, stride = native
    symbols = net.symbols(proj['id'])
    if count != int(site['count'], 0) or [symbols.resolve(site[k]) for k in ('pool', 'ring', 'tail')] != [pool, ring, tail]:
        return []
    if not all(_covers_bank(symbols, base, extent) for base, extent in ((pool, count * stride), (ring, count * 4), (tail, 4))):
        return []
    digest = hashlib.sha256(source.encode()).hexdigest()
    return [f'/* decompdecomp linked pool ring progress: {digest} {count} {stride} */']


def variants(source, name, header='', callees=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    facts = [(int(count), int(stride)) for key, count, stride in _FACT.findall(callees) if key == digest]
    if len(facts) != 1 or not (loop := _site(source, name, header)):
        return []
    count, stride = facts[0]
    if count != int(loop['count'], 0) or count % 4 or stride % 4 or not 4 <= count <= 256 or not 8 <= stride <= 1024:
        return []
    lead, tail, cursor, index = (loop[k] for k in ('lead', 'tail', 'cursor', 'index'))
    begin = source[loop.start():loop.start('index')]
    body = (
        f'{begin}for ({index} = 0; {index} < {loop["count"]}; {index}++) {{\n'
        f'{lead}    *{tail}++ = {cursor};\n'
        f'{lead}    {cursor} += 0x{stride:X};\n'
        f'{lead}}}'
    )
    return [(FAMILY, edit(source, [(*loop.span(), body)]))]
