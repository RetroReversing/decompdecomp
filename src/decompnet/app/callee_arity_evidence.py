"""Unused-register evidence for a bounded, trailing-only MIPS call repair."""

import json
import re

from decomprepair import call_evidence, callee_contracts
from decomprepair.integer_repair_support import IDENT, edit, locals_for, split_args
from decomprepair.pattern_repairs import close
from decomprepair.repair_preflight import _PROTO

from ..arch.mips_arity_evidence import MAX_WORDS, SECOND_ARG, THIRD_ARG, unused_argument, unused_second_argument
from ..arch.mips_profile_evidence import words_of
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
_THIRD_MARKER = re.compile(rf'^/\* decompdecomp MIPS unused third argument: ({IDENT}) \*/$', re.M)
_POINTER_TAIL_MARKER = re.compile(rf'^/\* decompdecomp MIPS unused pointer call tail: ({IDENT}) \*/$', re.M)
_POINTER_TAIL_CALL = re.compile(
    rf'\b(?P<callee>{IDENT})\s*\(\s*(?P<pointer>{IDENT})\s*,\s*&\s*{IDENT}\s*,\s*(?P=pointer)\s*\)',
)
_POINTER_TAIL_PROTO = re.compile(
    rf'^[ \t]*(?:extern[ \t]+)?f64[ \t]+(?P<name>{IDENT})\s*\('
    r'void[ \t]*\*(?P<tail>[ \t]*,[ \t]*void[ \t]*\*\*[ \t]*,[ \t]*void[ \t]*\*)\);$', re.M,
)
_POINTER_TAIL_PRELUDE = (
    '#ifndef M2C_DEFINES\n#define M2C_DEFINES\n'
    'typedef s32 M2C_UNK;\n'
    '#define M2C_FIELD(expr, type_ptr, offset) (*(type_ptr)((s8 *)(expr) + (offset)))\n'
    '#endif\n'
)
_ADDRESS = re.compile(rf'(?:\(\s*void\s*\*\s*\*\s*\)\s*)?&\s*({IDENT})')
_PUBLISH_MARKER = re.compile(
    rf'^/\* decompdecomp MIPS published halfword: ({IDENT}) ({IDENT}) ({IDENT}) ([0-9]+) ([0-9]+) ([0-9]+) ([0-9]+) \*/$',
    re.M,
)
_HEX = r'0x[0-9A-Fa-f]+'
_PUBLISHED_TARGET = re.compile(
    rf'^lui[ 	]+(?P<slot>\$a2), %hi\((?P<inner>{IDENT})\)\n'
    rf'(?:sb[^\n]+\n)?lw\s+(?P<owner_reg>\$\w+), 0x0\((?P<root_slot>\$\w+)\)\n'
    rf'addiu\s+(?P=slot), (?P=slot), %lo\((?P=inner)\)\n'
    rf'lw\s+(?P<child_reg>\$\w+), (?P<child_off>{_HEX})\((?P=owner_reg)\)\n'
    rf'(?:lui (?!(?P=slot),|(?P=owner_reg),|(?P=child_reg),)[^\n]+\n)?sw\s+(?P=child_reg), 0x0\((?P=slot)\)\n'
    rf'lh\s+\$a1, (?P<value_off>{_HEX})\((?P=child_reg)\)\n'
    rf'(?:addiu (?!\$a1,|(?P=slot),|(?P=owner_reg),)[^\n]+\n)?addiu\s+\$a1, \$a1, (?P<add>{_HEX})\n'
    rf'sh\s+\$a1, (?P<out_off>{_HEX})\((?P=owner_reg)\)',
    re.M,
)
_PUBLISHED_SOURCE = re.compile(
    rf'\b(?P<temp>{IDENT})\s*=\s*M2C_FIELD\((?P<owner>{IDENT}), M2C_UNK \*\*, (?P<child_off>{_HEX})\);\s*'
    rf'(?P<inner>{IDENT})\s*=\s*(?P=temp);\s*'
    rf'(?P<value>{IDENT})\s*=\s*M2C_FIELD\((?P=temp), s16 \*, (?P<value_off>{_HEX})\) \+ (?P<add>{_HEX});\s*'
    rf'M2C_FIELD\((?P=owner), s16 \*, (?P<out_off>{_HEX})\)\s*=\s*(?P=value);',
)
_WORD_TYPES = frozenset(('s8', 'u8', 's16', 'u16', 's32', 'u32'))
_RETURN_TYPES = _WORD_TYPES | {'void', 's64', 'u64', 'f32', 'f64'}
_LITERAL = re.compile(r'-?(?:0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*')


def without_markers(text):
    """Only the app's immutable-target reader can supply this evidence."""
    for pattern in (_MARKER, _THIRD_MARKER, _SIGNED_FOLLOWUP, _PUBLISH_MARKER, _POINTER_TAIL_MARKER):
        text = pattern.sub('', text)
    return text


def markers(callees):
    """Retain the verified facts when masking C preprocessor directives."""
    return '\n'.join(hit[0] for pattern in (_MARKER, _THIRD_MARKER, _SIGNED_FOLLOWUP, _PUBLISH_MARKER, _POINTER_TAIL_MARKER)
                     for hit in pattern.finditer(callees))


def _unused_third(store, project_id, callee, big_endian):
    if unused_argument(bytes(callee['target']), big_endian, THIRD_ARG):
        return True
    calls = sum(word >> 26 == 3 for word in words_of(callee['target'], big_endian))
    if calls > 1 or callee['vram'] is None:
        return False

    def leaf_unused(address):
        leaves = store.all(
            'SELECT target FROM functions WHERE project_id=? AND vram=? AND gone_mark IS NULL LIMIT 2',
            project_id, address,
        )
        if len(leaves) != 1 or not leaves[0]['target']:
            return False
        leaf = bytes(leaves[0]['target'])
        return (len(leaf) <= MAX_WORDS * 4 and not any(word >> 26 == 3 for word in words_of(leaf, big_endian))
                and unused_argument(leaf, big_endian, THIRD_ARG))

    return unused_argument(bytes(callee['target']), big_endian, THIRD_ARG,
                           vram=callee['vram'], callee_unused=leaf_unused)


def _linked_pointer_tail(store, project_id, caller, callee, big_endian):
    """Prove both trailing registers unused through at most two direct call edges."""
    address, code = dict(caller).get('vram'), dict(caller).get('target')
    if address is None or not code or callee['vram'] is None:
        return False
    linked = {
        ((address + 4 * (i + 1)) & 0xF0000000) | ((word & 0x03FFFFFF) << 2)
        for i, word in enumerate(words_of(code, big_endian)) if word >> 26 == 3
    }
    if callee['vram'] not in linked:
        return False
    targets = {callee['vram']: bytes(callee['target'])}

    def prove(address, register, ancestors):
        if address in ancestors or len(ancestors) > 2:
            return False
        if address not in targets:
            if len(targets) == 8:
                return False
            rows = store.all(
                'SELECT target FROM functions WHERE project_id=? AND vram=? AND gone_mark IS NULL LIMIT 2',
                project_id, address,
            )
            targets[address] = bytes(rows[0]['target']) if len(rows) == 1 and rows[0]['target'] else b''
        return unused_argument(
            targets[address], big_endian, register, vram=address, allow_fp_homes=True,
            callee_unused=lambda linked: prove(linked, register, (*ancestors, address)),
        )

    return all(prove(callee['vram'], register, ()) for register in (SECOND_ARG, THIRD_ARG))


def evidence(store, project_id, big_endian, fn, names, source=''):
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
    verified = {
        row['name']: row
        for row in rows
        if call_evidence.direct(fn['asm'], [row['name']], row['vram'])
        and unused_second_argument(bytes(row['target']), big_endian)
    }
    facts = [
        f"/* decompdecomp MIPS unused second argument: {name} */" for name in verified
    ]
    assembly = '\n'.join(' '.join(line.rsplit('*/', 1)[-1].split()) for line in fn['asm'].splitlines())
    clean_source = _blank(source)
    pointer_calls = {hit['callee'] for hit in _POINTER_TAIL_CALL.finditer(clean_source)}
    for row in rows:
        callee = row['name']
        if (callee in pointer_calls and call_evidence.direct(fn['asm'], [callee], row['vram'])
                and _linked_pointer_tail(store, project_id, fn, row, big_endian)):
            facts.append(f'/* decompdecomp MIPS unused pointer call tail: {callee} */')
    for callee, row in verified.items():
        if (re.search(rf'\b{re.escape(callee)}\s*\([^;{{}}]+,\s*(?:\(\s*void\s*\*\s*\*\s*\)\s*)?&\s*{IDENT}\s*\)',
                      clean_source) and _unused_third(store, project_id, row, big_endian)):
            facts.append(f'/* decompdecomp MIPS unused third argument: {callee} */')
            for shape in _PUBLISHED_TARGET.finditer(assembly):
                root = re.escape(shape['root_slot'])
                prefix = assembly[:shape.start()]
                owner = re.search(rf'^lui {root}, %hi\(({IDENT})\)\naddiu {root}, {root}, %lo\(\1\)\nlw \$\w+, 0x0\({root}\)\n$', prefix, re.M)
                following = re.search(r'^(?:jal|j|jr|b\w*) (.+)$', assembly[shape.end():], re.M)
                if not owner or owner.end() != len(prefix) or not following or following[0] != f'jal {callee}':
                    continue
                numbers = ' '.join(str(int(shape[key], 0)) for key in ('child_off', 'value_off', 'add', 'out_off'))
                facts.append(f'/* decompdecomp MIPS published halfword: {callee} {owner[1]} {shape["inner"]} {numbers} */')
    for hit in _SIGNED_CALL_PAIR.finditer(assembly):
        callee = hit['callee']
        if callee not in verified:
            continue
        facts.append(f'/* decompdecomp MIPS signed halfword followup: {callee} {hit["following"]} */')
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


def _signed_single_local(source, part, opening, callee, following, edits, arguments, extra, prelude):
    """Recover a cast-at-use form when all three actuals have established provenance."""
    if not following or arguments[0] != arguments[1]:
        return None
    declarations = [p for p in _PROTO.finditer(prelude) if p[1] == following]
    if len(declarations) != 1:
        return None
    following_type = callee_contracts.signature('void', declarations[0][2], named=False)
    if not following_type or following_type[1] != ('s32', 's32'):
        return None
    word = arguments[0]
    address = _ADDRESS.fullmatch(extra)
    if not re.fullmatch(IDENT, word) or not address or address[1] == word:
        return None
    symbol = re.escape(address[1])
    # Dropping an address expression does not evaluate the referenced object.
    # Require a plain external identifier so this cannot hide a call or indexing.
    if not re.search(rf'^\s*extern\s+{IDENT}\s*\*\s*{symbol}\s*;', prelude, re.M):
        return None
    decls = [decl for decl in locals_for(part) if decl['name'] == word]
    if len(decls) != 1 or not re.fullmatch(rf'\s*s32\s+{word}\s*;', decls[0].group()):
        return None
    run = re.compile(
        rf'\b{word}\s*=\s*\(s16\)\s*(?P<value>[^;{{}}]+);\s*'
        rf'{re.escape(callee)}\s*(?P<call>\([^;{{}}]+\))\s*;\s*'
        rf'{re.escape(following)}\s*\(\s*1\s*,\s*{word}\s*\)\s*;',
    )
    for hit in run.finditer(part.clean, decls[0].end(), part.end):
        if hit.start('call') != opening or not part.clean[part.opening+1:hit.start()].rstrip().endswith(('{', ';')):
            continue
        decl = decls[0]
        if any(not (hit.start() <= ref.start() < hit.end() or decl.start() <= ref.start() < decl.end())
               for ref in re.compile(rf'\b{word}\b').finditer(part.clean)):
            continue
        value = source[hit.start('value'):hit.end('value')].strip()
        if (not value.startswith('(') or close(value, 0) != len(value)
                or re.search(rf'\b{word}\b', hit['value']) or re.search(r'/[/*]', source[hit.start():hit.end()])):
            continue
        indent = source[source.rfind('\n', 0, hit.start()) + 1:hit.start()]
        if indent.strip():
            indent = '    '
        return edit(source, [
            *edits, (hit.start(), hit.end(),
                     f'{word} = {value[1:-1]};\n{indent}{callee}({word});\n{indent}{following}(1, (s16){word});'),
        ])
    return None


def _published_children(source, part, callee, evidence, actuals, edits):
    # Only the existing literal, local value, and address of the published slot.
    if not _LITERAL.fullmatch(actuals[0]):
        return []
    address = _ADDRESS.fullmatch(actuals[2])
    if not address:
        return []
    for hit in _PUBLISHED_SOURCE.finditer(part.clean, part.opening, part.end):
        temp, value, owner, inner = (hit[key] for key in ('temp', 'value', 'owner', 'inner'))
        coordinates = tuple(str(int(hit[key], 0)) for key in ('child_off', 'value_off', 'add', 'out_off'))
        if ((callee, owner, inner, *coordinates) not in evidence or actuals[1] != value or address[1] != inner
                or len({temp, value, owner, inner}) != 4):
            continue
        locals_ = {d['name']: d for d in locals_for(part)}
        if value not in locals_ or not re.fullmatch(rf'\s*s16\s+{value}\s*;', locals_[value].group()):
            continue
        pointer = list(re.finditer(rf'^([ \t]*)void\s*\*\s*{temp};[ \t]*\n',
                                   part.clean[part.opening:hit.start()], re.M))
        if len(pointer) != 1 or len(re.findall(rf'\b{temp}\b', part.clean)) != 4:
            continue
        if len(re.findall(rf'\b{value}\b', part.clean)) != 4 or re.search(r'/[/*]', source[hit.start():hit.end()]):
            continue
        if not part.clean[part.opening:hit.start()].rstrip().endswith(('{', ';')):
            continue
        start = part.opening + pointer[0].start()
        end = part.opening + pointer[0].end()
        indent = source[source.rfind('\n', 0, hit.start()) + 1:hit.start()]
        if indent.strip():
            continue
        run = (f'{inner} = M2C_FIELD({owner}, M2C_UNK **, {hit["child_off"]});\n{indent}'
               f'{value} = M2C_FIELD({inner}, s16 *, {hit["value_off"]}) + {hit["add"]};\n{indent}'
               f'M2C_FIELD({owner}, s16 *, {hit["out_off"]}) = {value};')
        common = [*edits, (start, end, ''), (hit.start(), hit.end(), run)]
        decl = locals_[value]
        return [(FAMILY, edit(source, [*common, (decl.start(), decl.end(), f's32 {value};')])),
                (FAMILY, edit(source, common))]
    return []


def minimal_prelude_pointer_tails(source, part, name, header, callees):
    """Accept the older generated field macro without allowing other directives."""
    if _POINTER_TAIL_PRELUDE not in source:
        return []
    clean = _blank(header + '\n' + source.replace(_POINTER_TAIL_PRELUDE, '', 1))
    if re.search(r'^\s*#', clean, re.M):
        return []
    return pointer_tail_variants(source, part, name, header, callees)


def pointer_tail_variants(source, part, name, header, callees):
    """Trim an unused address and a duplicate local pointer from a double-return call."""
    names = set(_POINTER_TAIL_MARKER.findall(callees))
    span = find(source, name)
    if not names or not span:
        return []
    candidates = []
    for proto in _POINTER_TAIL_PROTO.finditer(part.clean[:span[0]]):
        callee = proto['name']
        if callee not in names or callee == name:
            continue
        ref = re.compile(rf'\b{re.escape(callee)}\b')
        if ref.search(_blank(header)) or len(ref.findall(part.clean)) != 2:
            continue
        for call in _POINTER_TAIL_CALL.finditer(part.clean, part.opening, part.end):
            if call['callee'] != callee:
                continue
            pointer = re.escape(call['pointer'])
            if not re.search(rf'^[ \t]*void[ \t]*\*[ \t]*{pointer};$', part.clean[part.opening:call.start()], re.M):
                continue
            comma = part.clean.index(',', call.start(), call.end())
            if '/' in source[comma:call.end() - 1] or '/' in source[proto.start('tail'):proto.end('tail')]:
                continue
            candidates.append((FAMILY, edit(source, [
                (*proto.span('tail'), ''), (comma, call.end() - 1, ''),
            ])))
    return candidates


def variants(source, part, name, header, callees):
    """Trim proven unused operands in a candidate-owned declaration."""
    candidates = pointer_tail_variants(source, part, name, header, callees)
    names = set(_MARKER.findall(callees))
    if not names:
        return candidates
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
    unused_thirds = set(_THIRD_MARKER.findall(callees))
    publishes = set(_PUBLISH_MARKER.findall(callees))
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
            if len(types[1]) not in (2, 3):
                continue
            result, (first, second, *trailing) = types
            if trailing and (trailing != ['void**'] or callee not in unused_thirds):
                continue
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
        count = len(types[1]) if types else 2
        if len(args) != count:
            continue
        actuals = [actual[start:end].strip() for start, end in args]
        extra = actuals[1]
        if types:
            declared = split_args(proto[2])
            edits = [(proto.start(2) + declared[0][1], proto.end(2), '')]
        else:
            edits = [(proto.start(2), proto.end(2), 's16')]
        if count == 3:
            published = _published_children(source, part, callee, publishes, actuals,
                                            [*edits, (opening + 1 + args[0][1], end - 1, '')])
            candidates.extend(published)
            combined = (_signed_single_local(source, part, opening, callee, signed_followups.get(callee),
                                             edits, actuals[:2], actuals[2], declarations)
                        if first == 's16' else None)
            if combined:
                candidates.append((FAMILY, combined))
            continue
        if (types and first == 's16') or (not types and actual.lstrip().startswith('(s16)')):
            combined = _signed_followup(source, part, opening, callee, signed_followups.get(callee), edits)
            if combined:
                candidates.append((FAMILY, combined))
        if types and (_LITERAL.fullmatch(extra) or extra in caller_formals):
            edits.append((opening + 1 + args[0][1], end - 1, ''))
            candidates.append((FAMILY, edit(source, edits)))
    return candidates
