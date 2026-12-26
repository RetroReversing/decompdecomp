"""Unused-register evidence for a bounded, trailing-only MIPS call repair."""

import json
import re

from decomprepair import call_evidence, callee_contracts
from decomprepair.integer_repair_support import IDENT, edit, split_args
from decomprepair.pattern_repairs import close
from decomprepair.repair_preflight import _PROTO

from ..arch.mips_arity_evidence import MAX_WORDS, unused_second_argument
from ..forks.csource import _blank, find

FAMILY = 'callee_arity_trim'
_MARKER = re.compile(rf'^/\* decompdecomp MIPS unused second argument: ({IDENT}) \*/$', re.M)
_WORD_TYPES = frozenset(('s8', 'u8', 's16', 'u16', 's32', 'u32'))
_RETURN_TYPES = _WORD_TYPES | {'void', 's64', 'u64', 'f32', 'f64'}
_LITERAL = re.compile(r'-?(?:0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*')


def without_markers(text):
    """Only the app's immutable-target reader can supply this evidence."""
    return _MARKER.sub('', text)


def markers(callees):
    """Retain the verified facts when masking C preprocessor directives."""
    return '\n'.join(match[0] for match in _MARKER.finditer(callees))


def evidence(store, project_id, big_endian, fn, names):
    """Record generation-only facts about referenced, open callees."""
    if not names or not fn['asm']:
        return []
    rows = store.all(
        "SELECT name,vram,target FROM functions AS callee WHERE project_id=? AND status='open' "
        'AND gone_mark IS NULL AND target IS NOT NULL AND n_insns BETWEEN 1 AND ? '
        'AND name IN (SELECT value FROM json_each(?)) '
        'AND (SELECT count(*) FROM functions AS other WHERE other.project_id=callee.project_id '
        'AND other.name=callee.name AND other.gone_mark IS NULL)=1 '
        'ORDER BY name LIMIT 4',
        project_id, MAX_WORDS, json.dumps(names),
    )
    return [
        f"/* decompdecomp MIPS unused second argument: {row['name']} */"
        for row in rows
        if call_evidence.direct(fn['asm'], [row['name']], row['vram'])
        and unused_second_argument(bytes(row['target']), big_endian)
    ]


def variants(source, part, name, header, callees):
    """Trim only a plain trailing word in a candidate-owned two-word declaration."""
    names = set(_MARKER.findall(callees))
    if not names:
        return []
    span = find(source, name)
    if not span:
        return []
    signature = re.search(r'\(([^()]*)\)\s*$', part.clean[span[0]:part.opening])
    if not signature:
        return []
    caller_formals = set(re.findall(
        rf'(?:\A|,)\s*(?:s8|u8|s16|u16|s32|u32|int|unsigned(?:[ \t]+int)?)[ \t]+({IDENT})\s*(?=,|\Z)',
        signature[1],
    ))
    candidates = []
    for proto in _PROTO.finditer(part.clean[:span[0]]):
        callee = proto[1]
        if callee not in names or callee == name:
            continue
        reference = re.compile(rf'\b{re.escape(callee)}\b')
        # Another declaration, definition, call, address use or shared header may own the interface.
        if reference.search(_blank(header)) or len(reference.findall(part.clean)) != 2:
            continue
        call = re.search(rf'\b{re.escape(callee)}\s*\(', part.clean[part.opening:part.end])
        if not call:
            continue
        # An aggregate return may occupy a0 with a hidden result pointer.
        result = part.clean[proto.start():proto.start(1)].strip()
        result = re.sub(r'^(?:extern|static)\s+', '', result)
        types = callee_contracts.signature(result, proto[2], named=False)
        if not types or len(types[1]) != 2:
            continue
        result, (first, second) = types
        if result not in _RETURN_TYPES and not result.endswith('*'):
            continue
        if (first not in _WORD_TYPES and not first.endswith('*')) or second not in _WORD_TYPES:
            continue
        opening = part.opening + call.end() - 1
        end = close(part.clean, opening)
        if end is None:
            continue
        actual = part.clean[opening + 1:end - 1]
        args = split_args(actual)
        if len(args) != 2:
            continue
        extra = actual[args[1][0]:args[1][1]].strip()
        if not _LITERAL.fullmatch(extra) and extra not in caller_formals:
            continue
        declared = split_args(proto[2])
        if len(declared) != 2:
            continue
        candidates.append((FAMILY, edit(source, [
            (proto.start(2) + declared[0][1], proto.end(2), ''),
            (opening + 1 + args[0][1], end - 1, ''),
        ])))
    return candidates
