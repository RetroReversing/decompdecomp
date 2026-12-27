"""Keep the signed lookup and unsigned selector views of one halfword."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26
from .callback_symbol_evidence import _link_pair, _unchanged, _word
from .linked_narrow_selector import _linked_calls
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_halfword_views'
_FACT = re.compile(r'^/\* decompdecomp halfword views: ([0-9a-f]{64}) \*/$', re.M)
_SELECTOR = re.compile(rf'\b(?P<selector>{IDENT})\(\(\(u16\)~(?P<owner>{IDENT})->(?P<member>{IDENT})\) & 3\);')


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    selectors = list(_SELECTOR.finditer(clean, *span))
    if len(selectors) != 1:
        return None
    selection = selectors[0]
    owner, member = selection['owner'], selection['member']
    access = rf'{owner}->{member}'
    lookup = re.compile(rf'\b(?P<lookup>{IDENT})\((?P<signed>{access})\);')
    lookups = list(lookup.finditer(clean, span[0], selection.start()))
    prefix = clean[:span[0]]
    body = clean[slice(*span)]
    if len(lookups) != 1 or len(re.findall(rf'(?:->|\.)\s*{member}\b', clean)) != 2:
        return None
    getter = lookups[0]
    if (len(re.findall(rf'\b{getter["lookup"]}\b', body)) != 1
            or not re.search(rf'(?m)^void \*{getter["lookup"]}\(s16\);', prefix)
            or not re.search(rf'(?m)^void {selection["selector"]}\(\);', prefix)):
        return None
    pointer = re.search(rf'(?m)^extern (?P<type>{IDENT}) \*{owner};', prefix)
    if not pointer:
        return None
    record = pointer['type']
    definitions = list(re.finditer(
        rf'\btypedef struct {record}\s*\{{[^{{}}]*?(?P<signed>s16) {member};[^{{}}]*\}}\s*{record};', prefix,
    ))
    if len(definitions) != 1:
        return None
    changes = [(*definitions[0].span('signed'), 'u16'), (*getter.span('signed'), f'(s16){access}')]
    return getter['lookup'], selection['selector'], owner, changes


def _signed_argument(fn, lookup, owner, offset):
    words = words_of(fn['target'] or b'', True)
    relocs = _relocations(fn)
    calls = [i for i, word in enumerate(words) if word >> 26 == JAL
             and jump_target(word, fn['vram'] + 4 * i) == lookup]
    if len(calls) != 1 or calls[0] < 6 or relocs.get((4 * calls[0], R_MIPS_26)) != lookup:
        return False
    call = calls[0]
    value = words[call - 2]
    base = (value >> 21) & 31
    if not base or value != _word(0x21, base, 4, offset) or not _unchanged(words[call - 1:call], 4):
        return False
    for high in range(max(0, call - 16), call - 4):
        pair = _link_pair(words, relocs, high, high + 1)
        if not pair or pair[1] != owner:
            continue
        slot = pair[0]
        if words[call - 3] == _word(0x2B, slot, base, 0) and _unchanged(words[high + 2:call - 3], slot):
            return True
    return False


def evidence(net, store, proj, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    lookup, selector, owner, _ = site
    address = net.symbols(proj['id']).resolve(owner)
    if not address:
        return []
    rows = store.all(
        'SELECT name,vram,status,matched_source FROM functions WHERE project_id=? AND name IN (?,?) '
        'AND gone_mark IS NULL LIMIT 3', proj['id'], lookup, selector,
    )
    linked = {row['name']: row for row in rows}
    if len(rows) != 2 or set(linked) != {lookup, selector}:
        return []
    getter = linked[lookup]
    saved = getter['matched_source'] or ''
    span = find(saved, lookup)
    if getter['status'] != 'matched' or not span or not re.match(
            rf'\s*void\s+\*{lookup}\(s16 {IDENT}\)\s*\{{', _blank(saved[slice(*span)])):
        return []
    native = _linked_calls(fn, linked[selector]['vram'])
    if not native or native[0] != address or not _signed_argument(fn, getter['vram'], *native):
        return []
    return [f'/* decompdecomp halfword views: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, callees=''):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (site := _site(source, name)):
        return []
    return [(FAMILY, edit(source, site[-1]))]
