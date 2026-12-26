"""Unused-register evidence for a bounded, trailing-only MIPS call repair."""

import json
import re

from decomprepair import call_evidence, callee_contracts
from decomprepair.integer_repair_support import IDENT, edit, locals_for, split_args
from decomprepair.pattern_repairs import close
from decomprepair.repair_preflight import _PROTO

from ..arch.mips_arity_evidence import MAX_WORDS, unused_second_argument
from ..forks.csource import _blank, find

FAMILY = 'callee_arity_trim'
_SIGNED_FOLLOWUP = re.compile(
    rf'^/\* decompdecomp MIPS signed halfword followup: ({IDENT}) ({IDENT}) \*/$', re.M,
)
_SIGNED_CALL_PAIR = re.compile(
    rf'^sll\s+(?P<shift>\$\w+), \$\w+, 16\n'
    rf'sra\s+(?P<value>\$\w+), (?P=shift), 16\n'
    rf'sll\s+\$a0, (?P=value), 16\nsra\s+(?P<first>\$\w+), \$a0, 16\n'
    rf'or\s+\$a0, (?P=first), \$zero\nor\s+\$a1, (?P=value), \$zero\n'
    rf'jal\s+(?P<callee>{IDENT})\nsw\s+(?P=value), (?P<slot>0x[0-9A-Fa-f]+)\(\$sp\)\n'
    rf'lw\s+\$a1, (?P=slot)\(\$sp\)\njal\s+(?P<following>{IDENT})\n'
    r'addiu\s+\$a0, \$zero, 0x1$', re.M,
)
_MARKER = re.compile(rf'^/\* decompdecomp MIPS unused second argument: ({IDENT}) \*/$', re.M)
_WORD_TYPES = frozenset(('s8', 'u8', 's16', 'u16', 's32', 'u32'))
_RETURN_TYPES = _WORD_TYPES | {'void', 's64', 'u64', 'f32', 'f64'}
_LITERAL = re.compile(r'-?(?:0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*')


def without_markers(text):
    """Only the app's immutable-target reader can supply this evidence."""
    return _SIGNED_FOLLOWUP.sub('', _MARKER.sub('', text))


def markers(callees):
    """Retain the verified facts when masking C preprocessor directives."""
    return '\n'.join(hit[0] for pattern in (_MARKER, _SIGNED_FOLLOWUP)
                     for hit in pattern.finditer(callees))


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
    verified = [
        row['name']
        for row in rows
        if call_evidence.direct(fn['asm'], [row['name']], row['vram'])
        and unused_second_argument(bytes(row['target']), big_endian)
    ]
    facts = [
        f"/* decompdecomp MIPS unused second argument: {name} */" for name in verified
    ]
    assembly = re.sub(r'^/\*[^*\n]*\*/[ \t]*', '', fn['asm'], flags=re.M)
    facts.extend(f'/* decompdecomp MIPS signed halfword followup: {hit["callee"]} {hit["following"]} */'
                 for hit in _SIGNED_CALL_PAIR.finditer(assembly) if hit['callee'] in verified)
    return facts


def _signed_followup(source, part, opening, first, following, edits):
    """Keep one word local when both adjacent calls consume the same signed halfword."""
    if not following:
        return None
    local = rf'(?:\(s16\)\s*)?{IDENT}'
    run = re.compile(
        rf'(?P<word>{IDENT})\s*=\s*(?P<value>[^;{{}}]+);\s*'
        rf'(?P<alias>{IDENT})\s*=\s*(?:\(s(?:16|32)\)\s*)?(?P=word);\s*'
        rf'{re.escape(first)}\s*(?P<call>\(\s*(?P<first_arg>{local})\s*,\s*(?P<extra_arg>{local})\s*\))\s*;\s*'
        rf'{re.escape(following)}\s*\(\s*1\s*,\s*(?P=alias)\s*\)\s*;',
    )
    locals_by_name = {item['name']: item for item in locals_for(part)}
    for hit in run.finditer(part.clean, part.opening + 1, part.end):
        call_locals = {hit[slot].split(')')[-1].strip() for slot in ('first_arg', 'extra_arg')}
        if hit.start('call') != opening or not call_locals <= {hit['word'], hit['alias']}:
            continue
        if not part.clean[part.opening+1:hit.start()].rstrip().endswith(('{', ';')):
            continue
        word, alias = hit['word'], hit['alias']
        if word == alias or not {word, alias} <= locals_by_name.keys():
            continue
        if any(not re.fullmatch(rf'\s*s32\s+{re.escape(var)}\s*;', locals_by_name[var].group())
               for var in (word, alias)):
            continue
        # Every reference must be contained in these four statements or its own declaration.
        if any(any(not (hit.start() <= ref.start() < hit.end()
                        or decl.start() <= ref.start() < decl.end())
                   for ref in re.compile(rf'\b{re.escape(var)}\b').finditer(part.clean))
               for var, decl in ((word, locals_by_name[word]), (alias, locals_by_name[alias]))):
            continue
        if re.search(r'/[/*]', source[hit.start():hit.end()]):
            continue
        value = source[hit.start('value'):hit.end('value')].strip()
        # The only move is the sign cast. It commutes with the s16 prototype
        # and the literal first argument to the downstream call.
        if value.startswith('(s16)'):
            inner = value[5:].strip()
            if not inner.startswith('(') or close(inner, 0) != len(inner):
                continue
            value = inner[1:-1]
        if re.search(rf'\b(?:{re.escape(word)}|{re.escape(alias)})\b', hit['value']):
            continue
        line_start = source.rfind('\n', 0, hit.start()) + 1
        indent = source[line_start:hit.start()]
        if indent.strip():
            indent = '    '
        return edit(source, [
            *edits, (locals_by_name[alias].start(), locals_by_name[alias].end(), ''),
            (hit.start(), hit.end(),
             f'{word} = {value};\n{indent}{first}({word});\n{indent}{following}(1, (s16){word});'),
        ])
    return None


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
    signed_followups = dict(_SIGNED_FOLLOWUP.findall(callees))
    candidates = []
    from ..seeds import M2C_MACROS
    declarations = part.clean[:span[0]]
    if M2C_MACROS in source:
        declarations = re.sub(r'\bM2C_UNK\b', 's32    ', declarations)
    for proto in _PROTO.finditer(declarations):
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
        result = declarations[proto.start():proto.start(1)].strip()
        result = re.sub(r'^(?:extern|static)\s+', '', result)
        types = callee_contracts.signature(result, proto[2], named=False)
        if types:
            if len(types[1]) != 2:
                continue
            result, (first, second) = types
            if result not in _RETURN_TYPES and not result.endswith('*'):
                continue
            if (first not in _WORD_TYPES and not first.endswith('*')) or second not in _WORD_TYPES:
                continue
        elif proto[2].strip() or result not in _RETURN_TYPES:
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
        if types:
            declared = split_args(proto[2])
            edits = [(proto.start(2) + declared[0][1], proto.end(2), '')]
        else:
            edits = [(proto.start(2), proto.end(2), 's16')]
        if (types and first == 's16') or (not types and actual.lstrip().startswith('(s16)')):
            combined = _signed_followup(source, part, opening, callee, signed_followups.get(callee), edits)
            if combined:
                candidates.append((FAMILY, combined))
        if types and (_LITERAL.fullmatch(extra) or extra in caller_formals):
            edits.append((opening + 1 + args[0][1], end - 1, ''))
            candidates.append((FAMILY, edit(source, edits)))
    return candidates
