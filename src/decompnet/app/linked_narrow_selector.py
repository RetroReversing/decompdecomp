"""Compose a narrow selector spelling with a corroborated one-word call."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, fields, jump_target
from ..arch.mips_profile_evidence import words_of
from ..arch.mips_runtime import incoming_arguments
from ..forks.csource import _blank, find
from ..repairs._registry import RunError
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from . import library_registry
from .callback_symbol_evidence import _link_pair, _offset, _word
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_narrow_selector_call'
_RULE = 'narrow_parameter_prototype_unprototyped'
_FACT = re.compile(r'^/\* decompdecomp narrow selector call: ([0-9a-f]{64}) \*/$', re.M)
_CALL = re.compile(rf'\b(?P<callee>{IDENT})\((?P<selector>~(?P<access>(?P<owner>{IDENT})->(?P<member>{IDENT})) & 3)\);')


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    body = clean[slice(*span)]
    candidates = list(_CALL.finditer(clean, *span))
    if len(candidates) != 1:
        return None
    site = candidates[0]
    callee = site['callee']
    if len(re.findall(rf'\b{callee}\b', body)) != 2 or len(re.findall(rf'\b{callee}\(3\);', body)) != 1:
        return None
    declarations = clean[:span[0]]
    prototypes = list(re.finditer(rf'(?m)^[ \t]*(?:extern[ \t]+)?void {callee}\((?P<param>s16)\);', declarations))
    pointers = list(re.finditer(rf'(?m)^extern (?P<record>{IDENT}) \*{site["owner"]};', declarations))
    if len(prototypes) != 1 or len(pointers) != 1:
        return None
    record = pointers[0]['record']
    typed = re.search(rf'\btypedef struct {record}\s*\{{[^{{}}]*\bu16 {site["member"]};[^{{}}]*\}}\s*{record};',
                      declarations)
    if not typed:
        return None
    return site, prototypes[0].span('param')


def _linked_calls(fn, callee):
    words = words_of(fn['target'] or b'', True)
    relocs = _relocations(fn)
    calls = [index for index, word in enumerate(words) if word >> 26 == JAL
             and jump_target(word, fn['vram'] + 4 * index) == callee]
    if len(calls) != 2 or calls[0] < 7 or calls[1] + 1 >= len(words):
        return None
    if any(relocs.get((4 * index, R_MIPS_26)) != callee for index in calls):
        return None
    first, last = calls
    if words[last + 1] != _word(9, 0, 4, 3):
        return None
    complement = fields(words[first - 1])
    if complement[:3] != (0, 4, 0) or complement[-1] != 0x27 or not complement[3]:
        return None
    if words[first + 1] != _word(12, complement[3], 4, 3):
        return None
    if words[first - 2] or words[first - 4]:
        return None
    pair = _link_pair(words, relocs, first - 7, first - 6)
    load = words[first - 5]
    pointer = (load >> 16) & 31
    if pair:
        slot, owner = pair
        if load != _word(0x23, slot, pointer, 0):
            return None
    else:
        # A sibling can combine the relocated low half with the pointer load.
        high = words[first - 6]
        slot = (high >> 16) & 31
        owner = relocs.get(((first - 6) * 4, R_MIPS_HI16))
        if (not slot or not owner or high >> 16 != _word(15, 0, slot, 0) >> 16
                or load >> 16 != _word(0x23, slot, pointer, 0) >> 16
                or relocs.get(((first - 5) * 4, R_MIPS_LO16)) != owner
                or (((high & 0xFFFF) << 16) + _offset(load)) & 0xFFFFFFFF != owner):
            return None
    if not pointer:
        return None
    field = _offset(words[first - 3])
    if field < 0 or field % 2 or words[first - 3] != _word(0x25, pointer, 4, field):
        return None
    return owner, field


def _accepted_sibling(row, callee, owner, field):
    source = row['matched_source'] or ''
    span = find(source, row['name'])
    if not span or not re.search(rf'(?m)^void {callee["name"]}\(\);', _blank(source[:span[0]])):
        return False
    body = _blank(source[slice(*span)])
    name = callee['name']
    if len(re.findall(rf'\b{name}\b', body)) != 2 or len(re.findall(rf'\b{name}\(3\);', body)) != 1:
        return False
    if not re.search(rf'\b{name}\(\(\(u16\)[ \t]*\(?~[^;]{{1,120}}\)\s*& 3\);', body):
        return False
    return _linked_calls(row, callee['vram']) == (owner, field)


def evidence(net, store, proj, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    call, _ = site
    rows = store.all(
        'SELECT name,vram,asm FROM functions WHERE project_id=? AND name=? AND gone_mark IS NULL LIMIT 2',
        proj['id'], call['callee'],
    )
    if len(rows) != 1:
        return []
    callee = rows[0]
    linked = _linked_calls(fn, callee['vram'])
    if not linked or net.symbols(proj['id']).resolve(call['owner']) != linked[0]:
        return []
    arguments = incoming_arguments(callee['asm'] or '')
    if not arguments or arguments.get('integer') != ['$a0'] or any(
            arguments.get(key) for key in ('floating', 'mixed', 'incoming_stack_slots')):
        return []
    siblings = store.all(
        "SELECT name,vram,target,relocs,matched_source FROM functions WHERE project_id=? AND status='matched' "
        'AND gone_mark IS NULL AND name != ? AND relocs LIKE ? ORDER BY abs(vram - ?) LIMIT 24',
        proj['id'], fn['name'], f'%{callee["vram"]}]%', fn['vram'],
    )
    corroborated = {row['vram'] for row in siblings if _accepted_sibling(row, callee, *linked)}
    if len(corroborated) < 2:
        return []
    return [f'/* decompdecomp narrow selector call: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header='', callees='', asm=''):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not asm or not (site := _site(source, name)):
        return []
    call, prototype = site
    trimmed = edit(source, [(*prototype, '')])
    try:
        proposals = library_registry.run_rule(f'rule:{_RULE}', source=source, name=name, asm=asm, header=header, arch='mips')
    except RunError:
        return []
    if not any(child == trimmed for _, child in proposals):
        return []
    return [(FAMILY, edit(source, [(*prototype, ''), (*call.span('selector'), f'((u16)~{call["access"]}) & 3')]))]
