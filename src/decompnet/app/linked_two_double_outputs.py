"""Recover paired stack outputs from a project-backed o32 call contract."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..arch.mips_runtime import incoming_arguments
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26
from .double_call_site import _assembly
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_two_double_outputs'
_HEX = r'0x[0-9A-Fa-f]+'
_SLOT = r'sp[0-9A-F]{2,3}'
_FACT = re.compile(r'^/\* decompdecomp two double outputs: ([0-9a-f]{64}) \*/$', re.M)
_CALL = re.compile(
    rf'\b(?P<callee>{IDENT})\((?P<args>(?P<x>{IDENT}), (?P<y>{IDENT}), (?P<out1>{_SLOT}), (?P<out2>{_SLOT}), '
    r'0\.0, \(f64\) (?P=x), \(f64\) (?P=y))\);'
)
_ENTRY = re.compile(
    rf'^mtc1 \$a1, (?P<a>\$f\w+)\naddiu \$sp, \$sp, -(?P<frame>{_HEX})\nmtc1 \$a2, (?P<b>\$f\w+)\n'
    rf'cvt\.d\.s (?P<first>\$f\w+), (?P=a)\nsw \$s0, {_HEX}\(\$sp\)\nor \$s0, \$a0, \$zero\n'
    rf'sw \$ra, {_HEX}\(\$sp\)\nmfc1 \$a3, (?P=first)\nmfc1 \$a2, (?P=first)f\n'
    rf'cvt\.d\.s (?P<second>\$f\w+), (?P=b)\nswc1 (?P=second), 0x14\(\$sp\)\nswc1 (?P=second)f, 0x10\(\$sp\)\n'
    rf'addiu \$a0, \$sp, (?P<out1>{_HEX})\njal (?P<callee>{IDENT})\naddiu \$a1, \$sp, (?P<out2>{_HEX})$',
    re.M,
)
_CALLEE = re.compile(
    rf'^addiu \$sp, \$sp, -(?P<frame>{_HEX})\n'
    rf'lwc1 (?P<input>\$f\w+)f, (?P<stack_hi>{_HEX})\(\$sp\)\nlwc1 (?P=input), (?P<stack_lo>{_HEX})\(\$sp\)\n'
    rf'[\s\S]*?^sw \$a0, (?P<out1>{_HEX})\(\$sp\)\nsw \$a1, (?P<out2>{_HEX})\(\$sp\)\n'
    rf'sw \$a2, (?P<first_hi>{_HEX})\(\$sp\)\nsw \$a3, (?P<first_lo>{_HEX})\(\$sp\)\n'
    rf'[\s\S]*?^jal {IDENT}\nswc1 \$fa0, (?P<angle>{_HEX})\(\$sp\)\n'
    r'lwc1 (?P<first>\$f\w+)f, (?P=first_hi)\(\$sp\)\nlwc1 (?P=first), (?P=first_lo)\(\$sp\)\n'
    r'lw (?P<p1>\$\w+), (?P=out1)\(\$sp\)\ncvt\.s\.d (?P<radius>\$f\w+), (?P=first)\n'
    r'lwc1 \$fa0, (?P=angle)\(\$sp\)\nmul\.s (?P<x>\$f\w+), \$fv0, (?P=radius)\n'
    r'cvt\.d\.s (?P<dx>\$f\w+), (?P=x)\nswc1 (?P=dx), 0x4\((?P=p1)\)\nswc1 (?P=dx)f, 0x0\((?P=p1)\)\n'
    rf'jal {IDENT}\nswc1 (?P=radius), (?P<radius_slot>{_HEX})\(\$sp\)\n'
    r'lwc1 (?P=radius), (?P=radius_slot)\(\$sp\)\nlw (?P<p2>\$\w+), (?P=out2)\(\$sp\)\n'
    r'mul\.s (?P<y>\$f\w+), \$fv0, (?P=radius)\ncvt\.d\.s (?P<dy>\$f\w+), (?P=y)\n'
    r'swc1 (?P=dy), 0x4\((?P=p2)\)\nswc1 (?P=dy)f, 0x0\((?P=p2)\)$', re.M,
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    params = re.match(rf'void\s+{re.escape(name)}\(void \*{IDENT}, f32 (?P<x>{IDENT}), f32 (?P<y>{IDENT})\)\s*\{{',
                      clean[slice(*span)])
    calls = list(_CALL.finditer(clean, *span))
    if not params or len(calls) != 1:
        return None
    call = calls[0]
    if any(call[key] != params[key] for key in ('x', 'y')) or call['out1'] == call['out2']:
        return None
    callee = call['callee']
    prototype = re.search(
        rf'(?m)^[ \t]*(?:extern[ \t]+)?(?P<old>M2C_UNK {callee}\(f32, f32, f32 \*, f32 \*, M2C_UNK, f64, f64\));',
        clean[:span[0]],
    )
    if not prototype or len(re.findall(rf'\b{callee}\b', clean[slice(*span)])) != 1:
        return None
    changes = [(*prototype.span('old'), f'void {callee}(f64 *, f64 *, f64, f64)'),
               (*call.span('args'), f'&{call["out1"]}, &{call["out2"]}, (f64) {call["x"]}, (f64) {call["y"]}')]
    for slot in (call['out1'], call['out2']):
        decl = re.compile(rf'(?m)^[ \t]*(?P<array>f32 {slot}\[2\]);')
        declarations = list(decl.finditer(clean, span[0], call.start()))
        read = re.compile(rf'\b(?:M2C_BITWISE\(f64, {slot}\[0\]\)|(?:\(f64\)[ \t]*)?{slot}\[1\])')
        reads = list(read.finditer(clean, call.end(), span[1]))
        total = len(re.findall(rf'\b{slot}\b', clean[slice(*span)]))
        if (len(declarations) != 1 or not reads or total != len(reads) + 2
                or not any(hit[0].startswith('M2C_BITWISE') for hit in reads)
                or any(re.match(r'\s*(?:(?:<<|>>|[+*/%&|^-])?=(?!=)|\+\+|--)', clean[hit.end():])
                       or re.search(r'(?:&|\+\+|--)\s*\Z', clean[call.end():hit.start()]) for hit in reads)):
            return None
        changes.append((*declarations[0].span('array'), f'f64 {slot}'))
        changes.extend((*hit.span(), slot) for hit in reads)
    return call, changes


def _calls(fn, target):
    words = words_of(fn['target'] or b'', True)
    relocs = _relocations(fn)
    return [index for index, word in enumerate(words) if word >> 26 == JAL
            and jump_target(word, fn['vram'] + 4 * index) == target and relocs.get((4 * index, R_MIPS_26)) == target]


def _caller(fn, destination, site):
    assembly = _assembly(fn['asm'])
    matches = list(_ENTRY.finditer(assembly))
    if len(matches) != 1 or matches[0]['callee'] != site['callee'] or len(_calls(fn, destination)) != 1:
        return False
    native = matches[0]
    offsets = [int(native[key], 16) for key in ('out1', 'out2')]
    if offsets != [int(site[key][2:], 16) for key in ('out1', 'out2')]:
        return False
    if min(offsets) < 0x18 or abs(offsets[0] - offsets[1]) < 8 or max(offsets) + 8 > int(native['frame'], 16):
        return False
    for offset in offsets:
        if offset % 8 or not re.search(
                rf'^lwc1 (?P<pair>\$f\w+)f, 0x{offset:X}\(\$sp\)\nlwc1 (?P=pair), 0x{offset + 4:X}\(\$sp\)$',
                assembly[native.end():], re.M | re.I):
            return False
    return True


def _callee(fn):
    assembly = _assembly(fn['asm'])
    native = _CALLEE.search(assembly)
    if not native:
        return False
    frame = int(native['frame'], 16)
    if [int(native[key], 16) - frame for key in ('out1', 'out2', 'first_hi', 'first_lo', 'stack_hi', 'stack_lo')] != [0, 4, 8, 12, 16, 20]:
        return False
    words = words_of(fn['target'] or b'', True)
    if not words or sum(word >> 26 == JAL for word in words) != 2:
        return False
    branches = (1, 2, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17)
    if any(word >> 26 in branches or word >> 21 == 0x228 or word >> 26 == 0 and word & 63 in (8, 9)
           for word in words[:-2]):
        return False
    arguments = incoming_arguments(fn['asm'])
    return bool(arguments and arguments.get('integer') == ['$a0', '$a1', '$a2', '$a3']
                and arguments.get('incoming_stack_slots') == [5, 6] and not arguments.get('floating'))


def _sibling(row, callee):
    source = row['matched_source'] or ''
    span = find(source, row['name'])
    if not span or not _calls(row, callee['vram']):
        return False
    clean = _blank(source)
    name = callee['name']
    if not re.search(rf'\bvoid {name}\(f64 \*, f64 \*, f64, f64\);', clean[:span[0]]):
        return False
    body = clean[slice(*span)]
    hits = list(re.finditer(rf'\b{name}\(&(?P<a>{IDENT}), &(?P<b>{IDENT}),', body))
    if len(hits) != 1 or hits[0]['a'] == hits[0]['b']:
        return False
    return all(re.search(rf'\bf64 {hits[0][key]};', body[:hits[0].start()]) for key in ('a', 'b'))


def evidence(store, proj, console, fn, source):
    if not console.big_endian or not (site := _site(source, fn['name'])) or not fn['asm']:
        return []
    call, _ = site
    rows = store.all(
        'SELECT name,vram,asm,target FROM functions WHERE project_id=? AND name=? AND gone_mark IS NULL LIMIT 2',
        proj['id'], call['callee'],
    )
    if len(rows) != 1 or not rows[0]['asm'] or not _caller(fn, rows[0]['vram'], call) or not _callee(rows[0]):
        return []
    callee = rows[0]
    siblings = store.all(
        "SELECT name,vram,target,relocs,matched_source FROM functions WHERE project_id=? AND status='matched' "
        'AND name != ? AND gone_mark IS NULL AND relocs LIKE ? ORDER BY abs(vram - ?) LIMIT 16',
        proj['id'], fn['name'], f'%{callee["vram"]}]%', fn['vram'],
    )
    if not any(_sibling(row, callee) for row in siblings):
        return []
    return [f'/* decompdecomp two double outputs: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, callees=''):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (site := _site(source, name)):
        return []
    return [(FAMILY, edit(source, site[1]))]
