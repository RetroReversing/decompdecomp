"""Corroborate a discarded word-result contract from a bounded MIPS callee."""

import json
import re

from decomprepair import call_evidence, callee_contracts, mips_return_paths
from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips_arity_evidence import unused_argument
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find

FAMILY = 'known_call_signature'
_MARKER = re.compile(rf'^/\* decompdecomp MIPS unsigned halfword boolean callee: ({IDENT}) \*/$', re.M)
_NUMBER = r'(?:0[xX][0-9a-fA-F]+|[0-9]+)'


def without_markers(text):
    return _MARKER.sub('', text)


def markers(text):
    return '\n'.join(hit[0] for hit in _MARKER.finditer(text))


def _source_contract(source, name):
    span = find(source, name)
    if not span:
        return False
    clean = _blank(source[span[0]:span[1]])
    head = re.match(rf'^\s*s32\s+{re.escape(name)}\s*\(([^()]*)\)\s*{{', clean)
    returns = re.findall(r'\breturn\s*([^;]*);', clean)
    return (bool(head) and set(returns) == {'0', '1'}
            and callee_contracts.signature('s32', head[1], named=True) == ('s32', ('u16', 'u16')))


def _masked_arguments(target, first_branch, big_endian):
    words = words_of(target, big_endian)
    # The leaf homes each of these register arguments. No other memory access
    # through sp is allowed, so suppressing the two home stores here cannot
    # hide an independent read of an incoming stack word.
    homes = {0xAFA40000, 0xAFA50004}
    if any(((word >> 21) & 31 == 29 and word not in homes) or word >> 26 in (0x11, 0x31, 0x35, 0x39, 0x3D)
           for word in words):
        return False
    code = [0 if word in homes else word for word in words]
    byte_order = 'big' if big_endian else 'little'
    for register in (4, 5):
        masks = [i for i, word in enumerate(code[:first_branch])
                 if word >> 26 == 12 and (word >> 21) & 31 == register
                 and word & 0x001F0000 and word & 0xFFFF == 0xFFFF]
        if len(masks) != 1:
            return False
        # Model only this safe read of the original word. A later read of the
        # original register still blocks the proof unless it was overwritten.
        i = masks[0]
        code[i] = 0x3C000000 | (code[i] & 0x001F0000)
    stripped = b''.join(word.to_bytes(4, byte_order) for word in code)
    return all(unused_argument(stripped, big_endian, reg) for reg in (4, 5, 6, 7))


def _target_contract(asm, target, big_endian):
    decoded = mips_return_paths.graph(asm or '')
    if not decoded:
        return False
    rows, branches = decoded
    if (not target or len(rows) * 4 != len(target) or len(rows) > 96 or not branches
            or any(row.startswith(('jal ', 'jalr ', 'bal ')) for row in rows)
            or not _masked_arguments(target, min(branches), big_endian)):
        return False
    if mips_return_paths.contract(asm) != 'value':
        return False
    proof = mips_return_paths.read(asm)
    if not proof or proof['truncated']:
        return False
    definitions = {i for exit_ in proof['exits'] for i in exit_['definitions']}
    if -1 in definitions:
        return False
    writers = {re.sub(r'\s+', ' ', rows[i]) for i in definitions}
    words = words_of(target, big_endian)
    return (writers == {'addiu $v0, $zero, 0x1', 'or $v0, $zero, $zero'}
            and {words[i] for i in definitions} == {0x24020001, 0x00001025})


def _discarded_calls(clean, opening):
    return list(re.finditer(
        rf'^[ \t]*(?P<callee>{IDENT})\s*\(\s*(?P<left>{_NUMBER})\s*,\s*(?P<right>{_NUMBER})\s*\)\s*;',
        clean[opening:], re.M,
    ))


def evidence(store, project_id, fn, source, unmatched, big_endian=True):
    fn = dict(fn)
    if not unmatched or not fn.get('asm') or not fn.get('target') or fn.get('vram') is None:
        return []
    span = find(source, fn['name'])
    if not span:
        return []
    clean = _blank(source)
    opening = clean.find('{', span[0], span[1])
    if opening < 0:
        return []
    names = sorted({hit['callee'] for hit in _discarded_calls(clean[:span[1]], opening)} & set(unmatched))
    if not names:
        return []
    rows = store.all(
        "SELECT name,vram,asm,best_source,target FROM functions AS callee WHERE project_id=? AND status='open' "
        'AND gone_mark IS NULL AND n_insns BETWEEN 1 AND 96 AND name IN (SELECT value FROM json_each(?)) '
        'AND (SELECT count(*) FROM functions AS other WHERE other.project_id=callee.project_id '
        'AND other.name=callee.name AND other.gone_mark IS NULL)=1 LIMIT 4',
        project_id, json.dumps(names),
    )
    linked = {
        ((fn['vram'] + 4 * (i + 1)) & 0xF0000000) | ((word & 0x03FFFFFF) << 2)
        for i, word in enumerate(words_of(fn['target'], big_endian)) if word >> 26 == 3
    }
    return [
        f"/* decompdecomp MIPS unsigned halfword boolean callee: {row['name']} */" for row in rows
        if row['vram'] in linked and call_evidence.direct(fn['asm'], [row['name']], row['vram'])
        and _source_contract(row['best_source'] or '', row['name']) and _target_contract(row['asm'], row['target'], big_endian)
    ]


def variants(source, name, header, callees, part):
    names = set(_MARKER.findall(callees))
    if not names:
        return []
    start, _ = find(source, name)
    choices = []
    for call in _discarded_calls(part.clean[:part.end], part.opening):
        callee = call['callee']
        if callee not in names or any(int(call[arg], 16 if call[arg].lower().startswith('0x') else 10) > 65535 for arg in ('left', 'right')):
            continue
        ref = re.compile(rf'\b{re.escape(callee)}\b')
        if len(ref.findall(part.clean)) != 2 or ref.search(_blank(header)):
            continue
        proto = re.search(
            rf'^[ \t]*(?:extern[ \t]+)?(?P<ret>void)[ \t]+{callee}\s*\((?P<params>[^;{{}}()]+)\)\s*;',
            part.clean[:start], re.M,
        )
        if proto and callee_contracts.signature('void', proto['params'], named=False) == ('void', ('s32', 's32')):
            choices.append((FAMILY, edit(source, [
                (*proto.span('ret'), 's32'), (*proto.span('params'), 'u16, u16'),
            ])))
    return choices
