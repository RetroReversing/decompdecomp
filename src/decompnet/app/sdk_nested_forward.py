"""Typed nested-pointer forwarding guarded by project SDK and callback evidence."""

import hashlib
import json
import re

from decomprepair import m2c_field_record_view as record_view
from decomprepair.integer_repair_support import IDENT, edit
from decomprepair.repair_preflight import _PROTO

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from . import sdk_functions, sdk_nested_formatter
from .polish_scaffolding import PRELUDE

FAMILY = 'sdk_nested_global_forward'
_FACT = re.compile(rf'^/\* decompdecomp SDK nested forward: ({IDENT}) ({IDENT}) \*/$', re.M)
_NUMBER = r'(?:0x[0-9a-fA-F]+|[0-9]+)'
_PAIR = re.compile(rf'\b(?P<callee>{IDENT})\s*\(\s*&\s*(?P<owner>{IDENT})\s*,\s*&\s*(?P<inner>{IDENT})\s*\)')
_CALLBACK = re.compile(rf'\bM2C_FIELD\(\s*(?P<owner>{IDENT})\s*,\s*M2C_UNK\s*\*\s*\*\s*,\s*(?P<offset>{_NUMBER})\s*\)\s*=\s*&\s*(?P<callback>{IDENT})\s*;')


def ordinary_source(source):
    """Hide only the recognized m2c scaffolding when checking directives."""
    from ..seeds import M2C_MACROS

    prelude = PRELUDE.search(source)
    if not prelude:
        return source
    legacy = '\n'.join(line for line in M2C_MACROS.split('\n')
                        if not any(word in line for word in ('M2C_BITS_F32', 'M2C_PTR_FROM_F32', 'm2c_bits', 'm2c_fbits')))
    if prelude[0] not in (M2C_MACROS, legacy):
        return source
    return source[:prelude.start()] + source[prelude.end():]


def without_facts(text):
    return sdk_nested_formatter.without_facts(_FACT.sub('', text))


def evidence(store, proj, cfg, console, fn, source, net=None):
    """Pair a detected no-argument SDK call with a matched callback from this image."""
    if net is not None:
        facts = sdk_nested_formatter.evidence(net, store, proj, cfg, console, fn, source)
        if facts:
            return facts

    span = find(source, fn['name'])
    if not span or not fn['asm']:
        return []
    body = _blank(source)[span[0]:span[1]]
    calls = [hit for hit in _PAIR.finditer(body) if hit['callee'] != 'M2C_FIELD']
    callbacks = list(_CALLBACK.finditer(body))
    if len(calls) != 1 or len(callbacks) != 1:
        return []
    call, callback = calls[0], callbacks[0]
    if call['owner'] != callback['owner']:
        return []
    contract = sdk_functions.load_catalog(console).get(call['callee'])
    if not contract or not contract.zero_arguments:
        return []
    rows = store.all('SELECT name,vram,status,size,target,relocs,meta,matched_source,rom_offset,unit '
                     'FROM functions WHERE project_id=? AND gone_mark IS NULL AND name IN (?,?) LIMIT 3',
                     proj['id'], call['callee'], callback['callback'])
    targets = {row['name']: row for row in rows}
    if len(rows) != 2 or len(targets) != 2:
        return []
    sdk = targets.get(call['callee'])
    callback_row = targets.get(callback['callback'])
    if not sdk or not callback_row or callback_row['status'] != 'matched':
        return []
    if (not _verified_sdk(proj, cfg, sdk, contract.name)
            or not _calls_address(fn, sdk['vram'], console.big_endian)):
        return []
    target = re.escape(callback['callback'])
    if not re.search(rf'%hi\(\s*{target}\s*\)', fn['asm']):
        return []
    saved = _blank(callback_row['matched_source'] or '')
    if not re.search(rf'^\s*void\s+{target}\s*\(\s*void\s*\)\s*{{', saved, re.M):
        return []
    return [f'/* decompdecomp SDK nested forward: {call["callee"]} {callback["callback"]} */']


def _calls_address(fn, destination, big_endian):
    target = dict(fn).get('target') or b''
    if not target:
        return False
    for index, word in enumerate(words_of(target, big_endian)):
        pc = fn['vram'] + 4 * (index + 1)
        address = (pc & 0xF0000000) | ((word & 0x03FFFFFF) << 2)
        if word >> 26 == 3 and address == destination:
            return True
    return False


def _verified_sdk(proj, cfg, row, name):
    from .source_assembly import verified

    proof = json.loads(row['meta'] or '{}').get('verified_assembly') or {}
    return (isinstance(proof, dict) and proof.get('kind') == 'sdk' and proof.get('name') == name
            and proof.get('verification_method') != 'user-confirmed' and _current_sdk(proj, cfg, row, proof, verified))


def _current_sdk(proj, cfg, sdk, proof, verified):
    if verified(proj, sdk, cfg):
        return True
    # Compiler-range changes can invalidate an assembly verification without
    # changing the bytes that identified this SDK implementation.
    target = bytes(sdk['target'] or b'')
    return (sdk['status'] == 'asm' and proof.get('verified') is True
            and proof.get('verification_method') == 'sdk-signature' and len(target) == sdk['size']
            and bool(target) and proof.get('target_sha256') == hashlib.sha256(target).hexdigest())


def _forward_run(owner, inner):
    return re.compile(
        rf'\b(?P<temp>{IDENT})\s*=\s*M2C_FIELD\(\s*{owner}\s*,\s*void\s*\*\s*\*\s*,\s*(?P<link>{_NUMBER})\s*\)\s*;\s*'
        rf'{inner}\s*=\s*(?P=temp)\s*;\s*'
        rf'(?P<lhs>M2C_FIELD\(\s*(?P=temp)\s*,\s*u16\s*\*\s*,\s*(?P<flags>{_NUMBER})\s*\))\s*='
        rf'\s*\(u16\)\s*\(\s*(?P=lhs)\s*\|\s*\(\s*M2C_FIELD\(\s*{owner}\s*,\s*u16\s*\*\s*,\s*{_NUMBER}\s*\)'
        rf'\s*&\s*{_NUMBER}\s*\)\s*\)\s*;',
    )


def _tagged_records(layouts, owner, temp, callback_at, link_at, tags):
    outer, nested = layouts.get(owner), layouts.get(temp)
    if (not outer or not nested or outer.get(callback_at) != ('void *', 4)
            or outer.get(link_at) != ('void *', 4) or callback_at == link_at or len(nested) != 1
            or max(*outer, *nested) > 0x4000
            or {offset for offset, (kind, _) in outer.items() if kind == 'void *'} != {callback_at, link_at}):
        return None
    outer = dict(sorted(outer.items()))
    outer[link_at] = (tags[1] + ' *', 4)
    return (
        record_view._record(tags[1], dict(sorted(nested.items())))
        + record_view._record(tags[0], outer).replace(f'void *m{callback_at:X};', f'void (*m{callback_at:X})(void);')
    )


def variants(source, part, name, header, callees):
    facts = set(_FACT.findall(callees))
    if not facts:
        return sdk_nested_formatter.variants(source, part, name, header, callees, FAMILY)
    start, _ = find(source, name)
    clean = part.clean[part.opening:part.end]
    calls = [hit for hit in _PAIR.finditer(clean) if any(hit['callee'] == callee for callee, _ in facts)]
    callbacks = list(_CALLBACK.finditer(clean))
    if len(calls) != 1 or len(callbacks) != 1:
        return []
    call, callback = calls[0], callbacks[0]
    callee, owner, inner = call['callee'], call['owner'], call['inner']
    target = callback['callback']
    if (callee, target) not in facts or owner != callback['owner'] or len({callee, owner, inner, target}) != 4:
        return []
    run = _forward_run(re.escape(owner), re.escape(inner)).search(clean)
    if not run:
        return []
    temp = run['temp']
    if temp in {callee, owner, inner, target} or not clean[:run.start()].rstrip().endswith(('{', ';')):
        return []
    tags = (f'RepairOwner_{name}', f'RepairInner_{name}')
    names = (owner, inner, callee, target, temp, *tags)
    if any(re.search(rf'\b{re.escape(symbol)}\b', _blank(header)) for symbol in names):
        return []

    prelude = part.clean[:start]
    declarations = [list(re.finditer(rf'\bextern\s+void\s*\*\s*{symbol}\s*;', prelude))
                    for symbol in (owner, inner)]
    prototypes = [proto for proto in _PROTO.finditer(prelude) if proto[1] == callee]
    pointer = list(re.finditer(rf'\bextern\s+M2C_UNK\s+{target}\s*;', prelude))
    local = list(re.finditer(rf'\bvoid\s*\*\s*{temp}\s*;', clean))
    if any(len(items) != 1 for items in (*declarations, prototypes, pointer, local)):
        return []
    owner_decl, inner_decl, proto, callback_decl, local_decl = [items[0] for items in (*declarations, prototypes, pointer, local)]
    if (not re.fullmatch(r's32|u32', prelude[proto.start():proto.start(1)].strip())
            or not re.fullmatch(r'\s*void\s*\*\s*\*\s*,\s*void\s*\*\s*\*\s*', proto[2])):
        return []
    if any(re.search(rf'\b{tag}\b', part.clean) for tag in tags):
        return []

    fields = [hit for hit in record_view.FIELD.finditer(clean) if hit[1] in (owner, temp)]
    allowed = [(hit.start(), hit.end()) for hit in fields] + [call.span(), run.span(), local_decl.span()]
    if any(not any(lo <= ref.start() < hi for lo, hi in allowed)
           for ref in re.finditer(rf'\b(?:{owner}|{inner}|{temp})\b', clean)):
        return []
    if any(hit[1] == temp and not run.start('lhs') <= hit.start() < run.end() for hit in fields):
        return []
    if any(len(re.findall(rf'\b{symbol}\b', part.clean)) != count
           for symbol, count in ((callee, 2), (target, 2))):
        return []
    if any(len(re.findall(rf'\b{symbol}\b', prelude)) != 1 for symbol in (owner, inner)) or re.search(rf'\b{temp}\b', prelude):
        return []
    callback_at, link_at = int(callback['offset'], 0), int(run['link'], 0)
    layouts = record_view._layouts(clean)
    if any(hit[1] not in layouts for hit in fields):
        return []
    records = _tagged_records(layouts, owner, temp, callback_at, link_at, tags)
    if not records or re.search(r'/[/*]', source[part.opening+run.start():part.opening+run.end()]):
        return []

    pos = part.opening
    lhs = pos + run.start('lhs')
    indent = source[source.rfind('\n', 0, lhs) + 1:lhs]
    indent = indent if not indent.strip() else '    '
    edits = [
        (owner_decl.start(), owner_decl.start(), records),
        (owner_decl.start(), owner_decl.end(), f'extern {tags[0]} *{owner};'),
        (inner_decl.start(), inner_decl.end(), f'extern {tags[1]} *{inner};'),
        (proto.start(2), proto.end(2), 'void'),
        (callback_decl.start(), callback_decl.end(), f'void {target}(void);'),
        (pos + local_decl.start(), pos + local_decl.end(), ''),
        (pos + run.start(), pos + run.start('lhs'), f'{inner} = {owner}->m{link_at:X};\n{indent}'),
        (pos + call.start(), pos + call.end(), f'{callee}()'),
    ]
    for hit in fields:
        if run.start() <= hit.start() < run.start('lhs'):
            continue
        base = inner if hit[1] == temp else owner
        edits.append((pos + hit.start(), pos + hit.end(), f'{base}->m{int(hit[4], 0):X}'))
    return [(FAMILY, edit(source, edits))]
