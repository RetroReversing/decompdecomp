"""Recover float forwarding to a project-verified fixed matrix SDK transform."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..forks.csource import _blank, find
from .double_call_site import _assembly
from .linked_two_double_outputs import _calls
from .sdk_nested_forward import _verified_sdk, ordinary_source

FAMILY = 'sdk_fixed_transform_forward'
_NAME = 'guMtxXFML'
_TYPE = 'RepairFixedTransform'
_NUMBER = r'0x[0-9A-Fa-f]+'
_GPR = r'\$\w+'
_FPR = r'\$f\w+'
_FACT = re.compile(r'^/\* decompdecomp SDK fixed transform: ([a-f0-9]{64}) \*/$', re.M)
_ENTRY = re.compile(
    rf'^addiu \$sp, \$sp, -(?P<frame>{_NUMBER})\nmtc1 \$a2, (?P<x>{_FPR})\nmtc1 \$a3, (?P<y>{_FPR})\n'
    rf'sw \$a0, (?P<dst>{_NUMBER})\(\$sp\)\nsw \$a1, (?P<src>{_NUMBER})\(\$sp\)\n'
    rf'addiu \$a0, \$a1, (?P<matrix>{_NUMBER})\nsw \$ra, {_NUMBER}\(\$sp\)\n'
    rf'lw \$a3, (?P<z>{_NUMBER})\(\$sp\)\n'
    rf'addiu (?P<p1>{_GPR}), \$sp, (?P<o1>{_NUMBER})\n'
    rf'addiu (?P<p2>{_GPR}), \$sp, (?P<o2>{_NUMBER})\n'
    rf'addiu (?P<p3>{_GPR}), \$sp, (?P<o3>{_NUMBER})\n'
    r'mfc1 \$a1, (?P=x)\nmfc1 \$a2, (?P=y)\nsw (?P=p3), 0x18\(\$sp\)\nsw (?P=p2), 0x14\(\$sp\)\n'
    rf'jal {IDENT}\nsw (?P=p1), 0x10\(\$sp\)$',
)
_CALLER = re.compile(
    rf'^cvt\.s\.d (?P<x>{_FPR}), {_FPR}\nlw \$a1, {_NUMBER}\({_GPR}\)\n'
    rf'cvt\.s\.d (?P<y>{_FPR}), {_FPR}\nmfc1 \$a2, (?P=x)\n'
    rf'cvt\.s\.d (?P<z>{_FPR}), {_FPR}\nmfc1 \$a3, (?P=y)\n'
    rf'swc1 (?P=z), 0x10\(\$sp\)\njal {IDENT}\nsw {_GPR}, (?!0x10\(){_NUMBER}\(\$sp\)$',
)


def without_facts(text):
    return _FACT.sub('', text)


def _source_site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    if re.search(r'\S', _blank(ordinary_source(source[:span[0]]))) or clean[span[1]:].strip():
        return None
    sig = re.compile(
        rf'void\s+{re.escape(name)}\(u8 \*(?P<dst>{IDENT}), u8 \*(?P<src>{IDENT}), '
        rf'f32 (?P<x>{IDENT}), f32 (?P<y>{IDENT}), (?P<type>s32) (?P<z>{IDENT})\)\s*\{{\s*'
        rf'f32 (?P<o1>sp[0-9A-F]+);\s*f32 (?P<o2>sp[0-9A-F]+);\s*f32 (?P<o3>sp[0-9A-F]+);\s*'
        rf'{_NAME}\((?P<address>(?P=src) \+ (?P<matrix>{_NUMBER})), (?P=x), (?P=y), '
        r'(?P<bits>M2C_BITWISE\(f32, (?P=z)\)), &(?P=o1), &(?P=o2), &(?P=o3)\);',
    ).match(clean, *span)
    if not sig or len({sig[key] for key in ('dst', 'src', 'x', 'y', 'z', 'o1', 'o2', 'o3')}) != 8:
        return None
    if re.search(rf'\b{_NAME}\b', clean[sig.end():]) or len(re.findall(rf'\b{sig["z"]}\b', clean)) != 2:
        return None
    return span[0], sig


def _accept_caller(row, fn):
    sites = _calls(row, fn['vram'])
    source = _blank(row['matched_source'] or '')
    name = re.escape(fn['name'])
    # The accepted C preserves the explicit type at each caller lane.
    if (len(sites) != 1 or sites[0] < 7
            or not re.search(rf'\bvoid {name}\({IDENT} \*, {IDENT} \*, f32, f32, f32\);', source)):
        return False
    first = sites[0] - 7
    assembly = _instructions(row)
    return bool(_CALLER.fullmatch('\n'.join(assembly[first:first + 9])))


def _instructions(row):
    lines = [line for line in (row['asm'] or '').splitlines() if line.lstrip().startswith('/*')]
    if len(lines) * 4 != len(row['target'] or b''):
        return []
    return _assembly('\n'.join(lines)).splitlines()


def _forwarding(fn, callee, sig):
    if _calls(fn, callee) != [15]:
        return False
    entry = _ENTRY.fullmatch('\n'.join(_instructions(fn)[:17]))
    if not entry:
        return False
    frame, dst, src, z, matrix = (int(entry[key], 16) for key in ('frame', 'dst', 'src', 'z', 'matrix'))
    slots = [int(entry[key], 16) for key in ('o1', 'o2', 'o3')]
    return (frame % 8 == 0 and (dst, src, z) == (frame, frame + 4, frame + 16)
            and 0 < matrix < 0x4000 and matrix % 8 == 0 and matrix == int(sig['matrix'], 16)
            and slots == [int(sig[key][2:], 16) for key in ('o1', 'o2', 'o3')]
            and len(set(slots)) == 3 and all(0x1C <= slot <= frame - 4 and slot % 4 == 0 for slot in slots)
            and len({entry[key] for key in ('p1', 'p2', 'p3')}) == 3)


def evidence(store, proj, cfg, console, fn, source):
    site = _source_site(source, fn['name'])
    if not site or not console.big_endian:
        return []
    sdk = store.all(
        'SELECT name,vram,status,size,target,relocs,meta,matched_source,rom_offset,unit '
        'FROM functions WHERE project_id=? AND name=? AND gone_mark IS NULL LIMIT 2',
        proj['id'], _NAME,
    )
    if (len(sdk) != 1 or not _verified_sdk(proj, cfg, sdk[0], _NAME)
            or not _forwarding(fn, sdk[0]['vram'], site[1])):
        return []
    callers = store.all(
        'SELECT name,vram,target,relocs,matched_source,asm FROM functions '
        "WHERE project_id=? AND gone_mark IS NULL AND status='matched' AND relocs LIKE ? LIMIT 24",
        proj['id'], f'%{fn["vram"]}]%',
    )
    if not any(_accept_caller(row, fn) for row in callers):
        return []
    return [f'/* decompdecomp SDK fixed transform: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header, callees):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    if re.search(rf'\b(?:{_NAME}|{_TYPE})\b', _blank(header)) or not (site := _source_site(source, name)):
        return []
    start, sig = site
    definition = (f'typedef union {{ s32 words[16]; s64 alignment; }} {_TYPE};\n'
                  f'void {_NAME}({_TYPE} *, f32, f32, f32, f32 *, f32 *, f32 *);\n\n')
    return [(FAMILY, edit(source, [(start, start, definition),
                                   (*sig.span('type'), 'f32'),
                                   (*sig.span('address'), f'({_TYPE} *)({sig["address"]})'),
                                   (*sig.span('bits'), sig['z'])]))]
