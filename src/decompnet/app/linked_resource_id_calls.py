"""Refresh the matched void contracts of linked halfword-ID bookkeeping calls."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from .callback_symbol_evidence import _word
from .linked_packed_selector import _rd, _rt, _special
from .linked_two_double_outputs import _calls

FAMILY = 'linked_resource_id_calls'
_FACT = re.compile(r'^/\* decompdecomp resource ID calls: ([0-9a-f]{64}) \*/$', re.M)
_SITE = re.compile(
    rf'\b(?P<id>{IDENT}) = \*(?P<cursor>{IDENT});\s*(?P=cursor) \+= 1;\s*'
    rf'if \((?P<scratch>{IDENT})\[(?P=id)\] == (?P<condition>[12])\) \{{\s*'
    rf'(?P<callee>{IDENT})\((?P=id)(?P<tail>, (?P=id), (?P<count>{IDENT}))?\);\s*'
    rf'(?P<reload>{IDENT}) = (?P<left>{IDENT}) \+ (?P<right>{IDENT}) \+ 1;',
)


def without_facts(text):
    return _FACT.sub('', text)


def _sites(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    first, last = span
    sites = list(_SITE.finditer(clean, first, last))
    if len(sites) != 2 or [item['condition'] for item in sites] != ['2', '1']:
        return None
    release, acquire = sites
    if release['tail'] or not acquire['tail'] or acquire['count'] != acquire['reload']:
        return None
    if (any(release[key] != acquire[key] for key in ('scratch', 'reload', 'left', 'right'))
            or len({release['callee'], acquire['callee'], release['id'], acquire['id'],
                    release['cursor'], acquire['cursor'], release['reload']}) != 7):
        return None
    declarations = clean[first:release.start()]
    if not re.search(rf'\bu8 {release["scratch"]}\[0x100\];', declarations):
        return None
    if not re.search(rf'\bs32 {release["reload"]};', declarations):
        return None
    prototypes = []
    for item, old_args in zip(sites, ('u16', 'u16, u16, s32'), strict=True):
        callee = item['callee']
        if len(re.findall(rf'\b{callee}\b', clean)) != 2 or not re.search(rf'\bu16 {item["id"]};', declarations):
            return None
        prototype = re.search(rf'^(?:M2C_UNK|s32) {callee}\({old_args}\);', clean[:first], re.M)
        if not prototype:
            return None
        prototypes.append(prototype)
    return sites, prototypes


def _linked_call(fn, address, condition, id_reg):
    calls = _calls(fn, address)
    raw = words_of(fn['target'] or b'', True)
    if len(calls) != 1 or calls[0] < 8 or calls[0] + 1 >= len(raw):
        return False
    index = calls[0]
    literal, load, walk, add, activity, nop, branch, delay, _, argument = raw[index - 8:index + 2]
    cursor = (load >> 21) & 31
    comparison = _rt(literal)
    scratch_address = _rd(add)
    state = _rt(activity)
    regs = {cursor, comparison, scratch_address, state, id_reg, 19}
    return (
        len(regs) == 6 and 0 not in regs
        and literal == _word(9, 0, comparison, condition)
        and load == _word(0x25, cursor, id_reg, 0)
        and walk == _word(9, cursor, cursor, 2)
        and add == _special(0x21, 19, id_reg, scratch_address)
        and activity == _word(0x24, scratch_address, _rt(activity), 0)
        and (branch >> 16) == (_word(5, comparison, _rt(activity), 0) >> 16)
        and (branch & 0xFFFF) > 2 and nop == delay == 0
        and argument == (0 if id_reg == 4 else _special(0x25, left=id_reg, dest=4))
    )


def evidence(store, proj, console, fn, source):
    if not console.big_endian or not (found := _sites(source, fn['name'])):
        return []
    sites, _ = found
    names = [site['callee'] for site in sites]
    rows = store.all(
        "SELECT name,vram,matched_source FROM functions WHERE project_id=? AND status='matched' "
        'AND gone_mark IS NULL AND name IN (?,?) LIMIT 3',
        proj['id'], *names,
    )
    by_name = {row['name']: row for row in rows}
    if len(rows) != 2 or set(by_name) != set(names):
        return []
    for name, condition, id_reg in zip(names, (2, 1), (4, 5), strict=True):
        row = by_name[name]
        body = _blank(row['matched_source'] or '')
        if not re.search(rf'\bvoid {re.escape(name)}\(s32 {IDENT}\)\s*\{{', body):
            return []
        if not _linked_call(fn, row['vram'], condition, id_reg):
            return []
    return [f'/* decompdecomp resource ID calls: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header, callees):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (found := _sites(source, name)):
        return []
    sites, prototypes = found
    if {item['callee'] for item in sites}.intersection(re.findall(IDENT, _blank(header))):
        return []
    edits = [(*item.span(), f'void {site["callee"]}(s32);') for site, item in zip(sites, prototypes, strict=True)]
    edits.append((*sites[1].span('tail'), ''))
    return [(FAMILY, edit(source, edits))]
