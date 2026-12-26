"""Repair a pointer-plus-two-doubles o32 call using project-backed ABI evidence."""

import re

from decomprepair import callee_contracts
from decomprepair.integer_repair_support import IDENT, edit, locals_for, view

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..structs import ARGUMENT

FAMILY = 'forwarded_double_call_contract'
_NUMBER = r'(?:0x[0-9a-fA-F]+|[0-9]+)'
_MARKER = re.compile(rf'^/\* decompdecomp MIPS double call site: ({IDENT}) \*/$', re.M)
_SOURCE = re.compile(
    rf'\b(?P<local>{IDENT})\s*=\s*\*\(u8\s*\*\s*\*\)\((?P<owner>{IDENT}) \+ (?P<load>{_NUMBER})\);\s*'
    rf'(?P<helper>{IDENT})\((?P=local)\);\s*'
    rf'\*\(s16\s*\*\)\((?P=local) \+ (?P<result>{_NUMBER})\)\s*=\s*(?P<callee>{IDENT})'
    rf'\((?P<args>(?P=owner) \+ (?P<out>{_NUMBER}),\s*(?P<hole>{IDENT}),\s*'
    rf'\*\(s32\s*\*\)\((?P=local) \+ (?P<high>{_NUMBER})\),\s*'
    rf'\*\(s32\s*\*\)\((?P=local) \+ (?P<low>{_NUMBER})\),\s*'
    rf'\*\(f64\s*\*\)\((?P=local) \+ (?P<stack>{_NUMBER})\))\);'
)
_CALLER = re.compile(
    rf'^lui (?P<owner_reg>\$\w+), %hi\((?P<owner>{IDENT})\)\n'
    rf'lw (?P=owner_reg), %lo\((?P=owner)\)\((?P=owner_reg)\)\n'
    rf'(?P<setup>(?:(?:sw|lw|lui) [^\n]+\n){{0,6}})lw (?P<base>\$s[0-7]), (?P<load>{_NUMBER})\((?P=owner_reg)\)\n'
    rf'jal (?P<helper>{IDENT})\nor \$a0, (?P=base), \$zero\n'
    rf'lui \$a0, %hi\((?P=owner)\)\nlw \$a0, %lo\((?P=owner)\)\(\$a0\)\n'
    rf'lwc1 (?P<fp>\$f\w+)f, (?P<stack>{_NUMBER})\((?P=base)\)\n'
    rf'lwc1 (?P=fp), (?P<stack_low>{_NUMBER})\((?P=base)\)\n'
    rf'lw \$a2, (?P<high>{_NUMBER})\((?P=base)\)\nlw \$a3, (?P<low>{_NUMBER})\((?P=base)\)\n'
    rf'addiu \$a0, \$a0, (?P<out>{_NUMBER})\nswc1 (?P=fp)f, 0x10\(\$sp\)\n'
    rf'jal (?P<callee>{IDENT})\nswc1 (?P=fp), 0x14\(\$sp\)\n'
    rf'sh \$v0, (?P<result>{_NUMBER})\((?P=base)\)$',
    re.M,
)


def without_markers(source):
    return _MARKER.sub('', source)


def markers(callees):
    return '\n'.join(hit[0] for hit in _MARKER.finditer(callees))


def _assembly(text):
    return '\n'.join(' '.join(line.rsplit('*/', 1)[-1].split()) for line in text.splitlines())


def _contract(source, name):
    span = find(source, name)
    if not span:
        return False
    sig = re.match(rf'^\s*s16\s+{re.escape(name)}\s*\(([^()]*)\)\s*{{', _blank(source[span[0]:span[1]]))
    return bool(sig and callee_contracts.signature('s16', sig[1], named=True) == ('s16', ('s16*', 'f64', 'f64')))


def _caller_observes(fn, site, targets):
    asm = _assembly(fn['asm'])
    words = words_of(fn['target'], True)
    for call in _CALLER.finditer(asm):
        if any(site[key] != call[key] for key in ('callee', 'helper', 'owner')):
            continue
        if any(int(site[key], 0) != int(call[key], 0) for key in ('load', 'high', 'low', 'stack', 'out', 'result')):
            continue
        if int(call['stack_low'], 0) != int(site['stack'], 0) + 4:
            continue
        if re.search(rf'^(?:lw|lui) {re.escape(call["owner_reg"])},', call['setup'], re.M):
            continue
        # Direct target addresses must also agree with the symbolic listing.
        addresses = {(fn['vram'] + 4 * (i + 1)) & 0xF0000000 | (word & 0x03FFFFFF) << 2
                     for i, word in enumerate(words) if word >> 26 == 3}
        if targets <= addresses and all(len(re.findall(rf'^jal {key}$', asm, re.M)) == 1
                                       for key in (site['helper'], site['callee'])):
            return True
    return False


def _callee_observes(row):
    code = words_of(row['target'] or b'', True)
    if not 6 <= len(code) <= 128:
        return False
    # This entry makes a0 available through a1 before any use of incoming a1
    # and assembles the first double from a2/a3.
    if (code[0] >> 16 != 0x3C02 or code[1] >> 16 != 0x8C42
            or code[2:6] != [0x44876000, 0x44866800, 0xAFA40000, 0x00802825]):
        return False
    return bool(re.search(r'^lwc1 (?P<arg>\$f\w+)f, 0x10\(\$sp\)\nlwc1 (?P=arg), 0x14\(\$sp\)'
                          r'[\s\S]+?^sub\.d \$f\w+, \$f\w+, (?P=arg)$', _assembly(row['asm']), re.M))


def _typed_fields(net, proj, fn, address, offsets):
    recovered = net.structs(proj, fn)
    key = recovered.type_of((ARGUMENT, address, 0)) if recovered else None
    if key is None:
        return False
    layout = recovered.layout(key)
    users = {field.offset: field.functions for field in layout.fields if field.offset in offsets}
    if users.keys() != offsets:
        return False
    candidates = sorted(set.intersection(*users.values()))
    for candidate in candidates[:8]:
        if recovered.type_of((ARGUMENT, candidate, 0)) != key:
            continue
        rows = net.project_store(proj['id']).all(
            'SELECT name,matched_source,status FROM functions WHERE project_id=? AND vram=? '
            'AND gone_mark IS NULL LIMIT 2', proj['id'], candidate,
        )
        if len(rows) != 1 or rows[0]['status'] != 'matched' or not (source := rows[0]['matched_source']):
            continue
        name = re.escape(rows[0]['name'])
        clean = _blank(source)
        span = find(clean, rows[0]['name'])
        if not span:
            continue
        body = clean[span[0]:span[1]]
        param = re.search(rf'\b{name}\s*\(\s*{IDENT}\s*\*\s*({IDENT})(?=\s*[,\)])', body)
        if param:
            fields = {int(hit, 0) for hit in re.findall(
                rf'M2C_FIELD\(\s*{re.escape(param[1])}\s*,\s*f64\s*\*\s*,\s*({_NUMBER})\s*\)', body,
            )}
            if offsets <= fields:
                return True
    return False


def evidence(net, proj, fn, source, matched):
    """Only matched ABI, source layout, and linked target agreement authorize a trial."""
    fn = dict(fn)
    if not (getattr(net, 'structs', None) and 0 < (fn.get('n_insns') or 0) <= 64
            and fn.get('asm') and fn.get('target') and dict(proj).get('big_endian')):
        return []
    for site in _SOURCE.finditer(_blank(source)):
        callee, helper = site['callee'], site['helper']
        definitions = [row['matched_source'] for row in matched if row['name'] == callee]
        if len(definitions) != 1 or not _contract(definitions[0] or '', callee):
            continue
        high, low, stack = (int(site[key], 0) for key in ('high', 'low', 'stack'))
        if high % 8 or low != high + 4 or stack % 8 or stack == high or int(site['out'], 0) % 2:
            continue
        rows = net.project_store(proj['id']).all(
            'SELECT name,vram,target,asm FROM functions WHERE project_id=? AND gone_mark IS NULL AND name IN (?,?) LIMIT 3',
            proj['id'], callee, helper,
        )
        if len(rows) != 2:
            continue
        records = {row['name']: row for row in rows}
        if (callee in records and helper in records and records[callee]['asm']
                and _caller_observes(fn, site, {records[callee]['vram'], records[helper]['vram']})
                and _callee_observes(records[callee])
                and _typed_fields(net, proj, fn, records[helper]['vram'], {high, stack})):
            return [f'/* decompdecomp MIPS double call site: {callee} */']
    return []


def variants(source, name, header, callees):
    known = set(_MARKER.findall(callees))
    part = view(source, name) if known else None
    if not part:
        return []
    span = find(source, name)
    prelude = part.clean[:span[0]]
    for site in _SOURCE.finditer(part.clean, part.opening, part.end):
        callee, hole = site['callee'], site['hole']
        if (callee not in known or callee == name or len(re.findall(rf'\b{callee}\b', part.clean)) != 2
                or not part.clean[part.opening:site.start()].rstrip().endswith(('{', ';'))):
            continue
        if re.search(rf'\b{callee}\b', _blank(header)):
            continue
        if len(re.findall(rf'\b{hole}\b', part.clean)) != 2:
            continue
        decls = [decl for decl in locals_for(part) if decl['name'] == hole]
        if len(decls) != 1 or not re.fullmatch(rf'\s*s32\s+{hole}\s*;', decls[0].group()):
            continue
        proto = re.search(rf'^[ \t]*(?:extern[ \t]+)?s16[ \t]+{callee}\s*\((?P<params>[^;{{}}()]+)\)\s*;', prelude, re.M)
        if not proto or callee_contracts.signature('s16', proto['params'], named=False) != (
                's16', ('void*', 's32', 's32', 's32', 'f64')):
            continue
        if not re.search(rf'^\s*extern\s+u8\s*\*\s*{site["owner"]}\s*;', prelude, re.M):
            continue
        if re.search(r'/[/*]', source[site.start('args'):site.end('args')]):
            continue
        base = site['local']
        args = (f'(s16 *)({site["owner"]} + {site["out"]}), '
                f'*(f64 *)({base} + {site["high"]}), *(f64 *)({base} + {site["stack"]})')
        return [(FAMILY, edit(source, [
            (proto.start('params'), proto.end('params'), 's16 *, f64, f64'),
            (decls[0].start(), decls[0].end(), ''),
            (site.start('args'), site.end('args'), args),
        ]))]
    return []
