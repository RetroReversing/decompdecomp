"""Recover a matched o32 five-double call and a proven post-clamp readback."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26
from .double_call_site import _assembly
from .four_double_wrapper import _matched_abi
from .sdk_nested_formatter import _relocations

FAMILY = 'matched_five_double_owner_call'
_HEX = r'0[xX][0-9A-Fa-f]+'
_UNSIGNED = rf'(?:{_HEX}|0|[1-9][0-9]*)'
_FACT = re.compile(rf'^/\* decompdecomp five double owner call: ([0-9a-f]{{64}}) ({_HEX}) (clamp|call) \*/$', re.M)
_CALL = re.compile(
    rf'\b(?P<result>{IDENT}) = (?P<callee>{IDENT})\((?P<args>(?P<owner>{IDENT}), (?P<input>{IDENT}), '
    rf'\*\(f32 \*\)\((?P<child>{IDENT}) \+ (?P<low>{_UNSIGNED})\), '
    rf'\*\(f32 \*\)\((?P=child) \+ (?P<duplicate>{_UNSIGNED})\), '
    rf'\*\(f64 \*\)\((?P=owner) \+ (?P<g>{_HEX})\), \*\(f64 \*\)\((?P=owner) \+ (?P<h>{_HEX})\))\);'
)
_ABI = re.compile(
    rf'^lw (?P<child>\$\w+), (?P<link>{_HEX})\(\$a0\)\nmtc1 \$a3, \$fa0\n'
    rf'lwc1 (?P<lowreg>\$f\w+), (?P<low>{_HEX})\((?P=child)\)\n'
    rf'lwc1 (?P<highreg>\$f\w+), (?P<high>{_HEX})\((?P=child)\)\n'
    r'cvt\.d\.s (?P<third>\$f\w+), (?P=lowreg)\nswc1 (?P=third), 0x14\(\$sp\)\n'
    r'swc1 (?P=third)f, 0x10\(\$sp\)\n'
    rf'lwc1 (?P<fourth>\$f\w+), (?P<glo>{_HEX})\(\$a0\)\n'
    rf'lwc1 (?P=fourth)f, (?P<g>{_HEX})\(\$a0\)\nswc1 (?P=fourth), 0x1C\(\$sp\)\n'
    r'swc1 (?P=fourth)f, 0x18\(\$sp\)\ncvt\.d\.s \$fa1, (?P=highreg)\n'
    rf'lwc1 (?P<fifth>\$f\w+), (?P<hlo>{_HEX})\(\$a0\)\n'
    rf'lwc1 (?P=fifth)f, (?P<h>{_HEX})\(\$a0\)\n'
    rf'mtc1 \$a2, \$fa0f\nsw \$a0, (?P<home>{_HEX})\(\$sp\)\n'
    rf'swc1 (?P=fifth), 0x24\(\$sp\)\njal (?P<callee>{IDENT})\nswc1 (?P=fifth)f, 0x20\(\$sp\)\n'
    r'lw \$a0, (?P=home)\(\$sp\)$', re.M,
)
_CLAMP = re.compile(
    rf'\bif \(\((?P<value>{IDENT}) < 0\.0 \? -(?P=value) : (?P=value)\) < 1\.0\) \{{\s*'
    rf'(?P<write>[ \t]*\*\(f64 \*\)\((?P<owner>{IDENT}) \+ (?P<field>{_HEX})\) = 0\.0f;)\s*\}}'
    rf'\s*(?P<product>{IDENT}) = \*\(f64 \*\)\((?P=owner) \+ (?P<p>{_HEX})\) \* (?P=value);'
    rf'\s*{IDENT} = \*\(f64 \*\)\((?P=owner) \+ (?P<q>{_HEX})\) \* (?P=value);'
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    params = re.match(rf'void\s+{re.escape(name)}\(u8 \*(?P<owner>{IDENT}), f64 (?P<input>{IDENT})\) \{{', clean[slice(*span)])
    calls = list(_CALL.finditer(clean, *span))
    if not params or len(calls) != 1:
        return None
    call = calls[0]
    if (any(call[key] != params[key] for key in ('owner', 'input')) or int(call['low'], 0) != int(call['duplicate'], 0)
            or len({call[key] for key in ('owner', 'input', 'child', 'result', 'callee')}) != 5):
        return None
    owner, child, callee = (re.escape(call[key]) for key in ('owner', 'child', 'callee'))
    initial = re.compile(rf'(?m)^[ \t]*{child} = \*\(u8 \*\*\)\({owner} \+ (?P<link>{_UNSIGNED})\);')
    init = list(initial.finditer(clean, span[0], call.start()))
    decl = list(re.finditer(rf'(?m)^[ \t]*(?:extern[ \t]+)?f64[ \t]+{callee}\((?P<types>u8 \*(?:, f64){{5}})\);',
                            clean[:span[0]]))
    if len(init) != 1 or len(decl) != 1 or len(re.findall(rf'\b{callee}\b', clean[slice(*span)])) != 1:
        return None
    if re.search(rf'\b(?:{owner}|{child}|{re.escape(call["input"])})\s*=(?!=)', clean[init[0].end():call.start()]):
        return None
    clamp = _CLAMP.search(clean, call.end(), span[1])
    if clamp and (clamp['owner'] != call['owner'] or not re.search(
            rf'\b{clamp["value"]} = \*\(f64 \*\)\({owner} \+ {clamp["field"]}\);', clean[call.end():clamp.start()])):
        clamp = None
    return call, decl[0].span('types'), int(init[0]['link'], 0), clamp


def _clamp_seen(asm, clamp):
    if not clamp:
        return False
    high = int(clamp['field'], 16)
    p, q = (int(clamp[key], 16) for key in ('p', 'q'))
    if any(offset % 8 for offset in (high, p, q)) or len({high, p, q}) != 3:
        return False
    return bool(re.search(
        rf'^bc1f (?P<done>\.L\w+)\nnop\nmtc1 \$zero, (?P<zero>\$f\w+)f\nmtc1 \$zero, (?P=zero)\n'
        rf'swc1 (?P=zero)f, 0x{high:X}\(\$a0\)\nswc1 (?P=zero), 0x{high + 4:X}\(\$a0\)\n'
        rf'lwc1 (?P<local>\$f\w+), 0x{high + 4:X}\(\$a0\)\nlwc1 (?P=local)f, 0x{high:X}\(\$a0\)\nnop\n'
        rf'(?P=done):\nlwc1 (?P<x>\$f\w+)f, 0x{p:X}\(\$a0\)\nlwc1 (?P=x), 0x{p + 4:X}\(\$a0\)\n'
        rf'lwc1 (?P<y>\$f\w+)f, 0x{q:X}\(\$a0\)\nmul\.d \$f\w+, (?P=x), (?P=local)\n'
        rf'lwc1 (?P=y), 0x{q + 4:X}\(\$a0\)\n[^\n]+\n[^\n]+\n[^\n]+\nmul\.d \$f\w+, (?P=y), (?P=local)$',
        asm, re.M | re.I,
    ))


def evidence(store, proj, console, fn, source):
    if not console.big_endian or not (site := _site(source, fn['name'])) or not fn['asm'] or not fn['target']:
        return []
    call, _, link, clamp = site
    asm = _assembly(fn['asm'])
    setups = list(_ABI.finditer(asm))
    if len(setups) != 1:
        return []
    native = setups[0]
    if (call['callee'] != native['callee'] or link != int(native['link'], 16)
            or len(re.findall(rf'^jal {call["callee"]}$', asm, re.M)) != 1
            or any(int(call[key], 0) != int(native[key], 16) for key in ('low', 'g', 'h'))):
        return []
    lo, hi, g, h = (int(native[key], 16) for key in ('low', 'high', 'g', 'h'))
    if (hi == lo or hi % 4 or lo % 4 or h != g + 8 or g % 8
            or any(int(native[key + 'lo'], 16) != int(native[key], 16) + 4 for key in ('g', 'h'))):
        return []
    rows = store.all(
        "SELECT name,vram,matched_source FROM functions WHERE project_id=? AND name=? AND status='matched' "
        'AND gone_mark IS NULL LIMIT 2', proj['id'], call['callee'],
    )
    if len(rows) != 1 or not _matched_abi(rows[0], 5):
        return []
    words = words_of(fn['target'], True)
    first = next(((4 * index, jump_target(word, fn['vram'] + 4 * index))
                  for index, word in enumerate(words) if word >> 26 == JAL), None)
    if not first or first[1] != rows[0]['vram'] or _relocations(fn).get((first[0], R_MIPS_26)) != first[1]:
        return []
    mode = 'clamp' if _clamp_seen(asm[native.end():], clamp) else 'call'
    return [f'/* decompdecomp five double owner call: {hashlib.sha256(source.encode()).hexdigest()} 0x{hi:X} {mode} */']


def variants(source, name, callees=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    facts = {(offset, mode) for key, offset, mode in _FACT.findall(callees) if key == digest}
    if len(facts) != 1 or not (site := _site(source, name)):
        return []
    high, mode = facts.pop()
    call, types, _, clamp = site
    if int(high, 16) == int(call['low'], 0) or int(high, 16) % 4 or (mode == 'clamp' and not clamp):
        return []
    owner, child = call['owner'], call['child']
    args = (call['input'], f'*(f32 *)({child} + {high})', f'*(f32 *)({child} + {call["low"]})',
            f'*(f64 *)({owner} + {call["g"]})', f'*(f64 *)({owner} + {call["h"]})')
    changes = [(*types, ', '.join(('f64',) * 5)), (*call.span('args'), ', '.join(args))]
    if mode == 'clamp':
        point = clamp.end('write')
        line = source[source.rfind('\n', 0, point) + 1:point]
        indentation = line[:len(line) - len(line.lstrip())]
        changes.append((point, point, f'\n{indentation}{clamp["value"]} = *(f64 *)({owner} + {clamp["field"]});'))
    return [(FAMILY, edit(source, changes))]
