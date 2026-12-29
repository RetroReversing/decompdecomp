"""Select bounded library repairs using evidence owned by the project."""
import json
import re

from decomprepair import (
    array_stride_repairs,
    inferred_layout_repairs,
    matched_prototype_repairs,
    target_call_arity_repairs,
)
from decomprepair.integer_repair_support import calls as call_spans
from decomprepair.integer_repair_support import edit, locals_for, split_args, view

from .. import arch as processors
from .. import structs
from ..arch import mips_returns
from ..candidate_scope import callees
from . import call_signatures
from . import model_replay_evidence as trace
from .measured_mips_repairs import _indexed_fields

CALL = 'cross_function_call'
RECORD = 'cross_function_record'
# A call that passes fewer arguments than its callee's own code reads, the callee having no matched C: the argument
# added to the call and the prototype, one child per value it could be (call_signatures.unpassed_arguments). It lives
# here, not in the library, because the gate is another function's assembly, which a library repair never sees.
MISSING = 'callee_reads_unpassed_argument'
# The same for a callee whose matched C takes one argument more than the call passes: m2c writes `f();` where the value is
# still in the register from the call before (`x = alloc(8); f();`). Any processor: the callee's C is the evidence.
DROPPED = 'matched_callee_takes_another_argument'
# And the other way round, for a callee without C that no run of can use its last argument: m2c reads a value another
# call's set-up left in the delay slot above (`func_8004FCC0(x, 3)` where the 3 is for the call below).
SURPLUS = 'callee_never_uses_the_last_argument'
FAMILIES = (CALL, RECORD, array_stride_repairs.FAMILY, MISSING, DROPPED, SURPLUS)
MISSING_CHILDREN = 4  # per call
DROPPED_CHILDREN = 24  # per function
# a local's declaration, pointers included (integer_repair_support.locals_for lists the integers only)
DECLARED = re.compile(r'^[ \t]*((?!(?:return|goto|else|case)\b)(?:(?:const|volatile|unsigned|signed|struct|union)\s+)*'
                      r'[A-Za-z_]\w*[\s*]+)([A-Za-z_]\w*)[ \t]*[=;,]', re.M)
MISSING_REACH = 480  # characters of the function's text before the call a candidate value must appear in


def argument_reads(asm):
    """Find arguments consumed before replacement in the callee's straight-line entry."""
    pending = set(target_call_arity_repairs.ARGREG)
    reads = set()
    for line in mips_returns.instructions(asm)[:32]:
        if trace._op(line) in trace._MIPS_BRANCHES | trace._MIPS_CALLS:
            break
        effects = {reg: trace._access(line, '$'+reg) for reg in pending}
        if None in effects.values():
            break
        reads.update(reg for reg, (_, use) in effects.items() if use)
        pending.difference_update(reg for reg, (write, use) in effects.items() if write or use)
        if not pending:
            break
    return reads


def call_variants(net, proj, fn, source, header, asm):
    """Combine target argument preparation with the selected callee's measured and C contracts."""
    preparation = {}
    for name, writes in target_call_arity_repairs.calls(asm):
        preparation.setdefault(name, []).append(writes)
    if not preparation:
        return []
    store = net.project_store(proj['id'])
    result = []
    roots = [source, *(child for _, child in target_call_arity_repairs.variants(source, fn['name'], asm))]
    for selected in callees(net, proj, fn, source, max_source_chars=16000):
        name = selected['name']
        sites = preparation.get(name)
        if not sites:
            continue
        rows = store.all('SELECT * FROM functions WHERE project_id=? AND name=? LIMIT 2', proj['id'], name)
        if len(rows) != 1 or rows[0]['id'] == fn['id']:
            continue
        callee_asm = net._asm_text(rows[0], proj)
        reads = argument_reads(callee_asm)
        if not reads or not all(reads <= writes.keys() for writes in sites):
            continue
        definition = selected['matched_source']
        result_use = mips_returns.result(callee_asm, asm, name) or {}
        original = prototype(source, name)
        if original is None:
            continue
        for root in roots:
            before = prototype(root, name)
            if before is None or (root != source and before['params'] == original['params']):
                continue
            for _, candidate in matched_prototype_repairs.variants(root, fn['name'], header, definition):
                if prototype(candidate, name)['result'] != before['result'] and not result_use.get('caller_consumes'):
                    continue
                if (CALL, candidate) not in result:
                    result.append((CALL, candidate))
                if len(result) == 3:
                    return result
    return result


def prototype(source, name):
    return next((m for m in matched_prototype_repairs.PROTO.finditer(source)
                 if m['callee'] == name), None)


def record_variants(net, proj, fn, source):
    """Prioritize typed drafts whose offsets and widths agree with independent accesses."""
    candidates = inferred_layout_repairs.variants(source, fn['name'], proj['arch'])
    if not candidates:
        return []
    part = view(source, fn['name'])
    signature = part.clean[:part.opening]
    parameters = re.search(r'\b'+re.escape(fn['name'])+r'\s*\(([^()]*)\)\s*$', signature)
    if not parameters or (found := net.structs(proj)) is None:
        return []
    accesses = inferred_layout_repairs.accesses(part.body)
    result = []
    for index, (start, end) in enumerate(split_args(parameters[1])):
        arg = re.search(r'\b([A-Za-z_]\w*)\s*$', parameters[1][start:end])
        if not arg:
            continue
        key = found.type_of((structs.ARGUMENT, fn['vram'], index))
        if key is None:
            continue
        layout = found.layout(key)
        fields = {f.offset: f for f in layout.fields}
        hits = {(typ, offset) for _, _, base, typ, offset in accesses if base == arg[1]}
        if len(hits) < 2:
            continue
        for typ, offset in hits:
            field = fields.get(offset)
            if (field is None or field.others or not field.functions-{fn['vram']}
                    or inferred_layout_repairs.CANONICAL.get(field.ctype(), field.ctype()) != typ):
                break
        else:
            prefix = '__repair_record_'+arg[1]
            result.extend((RECORD, candidate) for _, candidate in candidates
                          if re.search(r'\}\s+'+re.escape(prefix)+r'_*;', candidate))
    return result


def add_argument(source, name, callee, index, value, ctype, header='', declare=True):
    """`source` with `value` appended to the `index`th call of `callee` in `name` and a `ctype` parameter appended to
    `callee`'s prototype, or None when the edit is not plainly safe: the prototype must be the source's own single
    declaration (one the header owns cannot be changed from here, and a second declaration would contradict it), or
    absent everywhere (an implicit declaration takes the argument as it is). Without `declare` only the call changes."""
    part = view(source, name)
    if not part:
        return None
    spans = list(call_spans(part, callee))
    if index >= len(spans):
        return None
    start, end = spans[index]
    inner = part.source[start:end]
    edits = [(start, end, f'{inner.rstrip()}, {value}' if inner.strip() else value)]
    if not declare:
        return edit(source, edits)
    declared = [m for m in re.finditer(rf'\b{re.escape(callee)}\s*\(([^(){{}};]*)\)\s*;', part.clean)
                if not part.opening < m.start() < part.end]
    if len(declared) == 1:
        parameters = declared[0][1].strip()
        if parameters.endswith('...'):
            return None
        edits.append((declared[0].start(1), declared[0].end(1),
                      ctype if parameters in ('', 'void') else f'{parameters}, {ctype}'))
    elif declared or callee in call_signatures.prototypes(header):
        return None
    return edit(source, edits)


def _scalars(part, name):
    """{identifier: its declared type} for the function's plain integer locals and parameters."""
    found = {decl['name']: ' '.join(decl['type'].split()) for decl in locals_for(part)}
    signature = re.search(r'\b' + re.escape(name) + r'\s*\(([^()]*)\)\s*$', part.clean[:part.opening])
    for start, end in split_args(signature[1]) if signature else ():
        parameter = re.fullmatch(r'\s*((?:unsigned\s+|signed\s+)?\w+)\s+([A-Za-z_]\w*)\s*', signature[1][start:end])
        if parameter and call_signatures.CANON.get(' '.join(parameter[1].split())):
            found.setdefault(parameter[2], ' '.join(parameter[1].split()))
    return found


def missing_argument_variants(net, proj, fn, source, header, asm):
    """One child per candidate value for each call whose callee, without matched C, reads one argument register
    more than the call passes. Candidates are the function's integer locals and parameters named in the text just
    before the call, nearest first; when the target shows what left the value in that register (an
    `andi ..., 0xFFFF`: a u16), the ones of that type come first. The judge keeps what matches."""
    processor = processors.get(proj['arch'])
    part = view(source, fn['name'])
    if not processor.entry_arguments or not part:
        return []
    own = call_signatures.body(source, fn['name']) or source
    names = sorted({c['callee'] for c in call_signatures.calls(own)} - {fn['name']})
    if not names:
        return []
    store = net.project_store(proj['id'])
    matched = {r['name'] for r in store.all(
        "SELECT name FROM functions WHERE project_id=? AND status='matched' AND matched_source IS NOT NULL AND name "
        "IN (SELECT value FROM json_each(?))", proj['id'], json.dumps(names))}
    listings = call_signatures.unmatched_listings(store, proj, names, matched)
    found = call_signatures.unpassed_arguments(fn['name'], source, header, None, asm, None, listings, processor)
    scalars = _scalars(part, fn['name'])
    result = []
    for entry in found:
        register = f"$a{entry['passed']}"
        if entry['reads'] != entry['passed'] + 1 or entry['registers'] != [register]:
            continue  # two or more missing, or a float: which value goes where is not one edit
        spans = list(call_spans(part, entry['callee']))
        if entry['index'] >= len(spans):
            continue
        at = spans[entry['index']][0]
        before = part.clean[max(part.opening + 1, at - MISSING_REACH):at]
        seen = {}
        for hit in re.finditer(r'[A-Za-z_]\w*', before):
            if hit[0] in scalars:
                seen[hit[0]] = hit.start()
        wanted = (entry['held'].get(register) or {}).get('ctype')
        ordered = sorted(seen, key=lambda v: (bool(wanted) and call_signatures.CANON.get(scalars[v]) != wanted,
                                              -seen[v]))
        for value in ordered[:MISSING_CHILDREN]:
            child = add_argument(source, fn['name'], entry['callee'], entry['index'], value, scalars[value], header)
            if child and child != source and (MISSING, child) not in result:
                result.append((MISSING, child))
    return result


def surplus_argument_variants(net, proj, fn, source, header):
    """One child per callee without matched C whose own code cannot use the last argument the source passes it: that
    argument gone from every call and from the source's prototype."""
    processor = processors.get(proj['arch'])
    part = view(source, fn['name'])
    own = call_signatures.body(source, fn['name'])
    if not processor.argument_unused or not part or not own:
        return []
    names = sorted({c['callee'] for c in call_signatures.calls(own)} - {fn['name']})
    if not names:
        return []
    store = net.project_store(proj['id'])
    matched = {r['name'] for r in store.all(
        "SELECT name FROM functions WHERE project_id=? AND status='matched' AND matched_source IS NOT NULL AND name "
        "IN (SELECT value FROM json_each(?))", proj['id'], json.dumps(names))}
    result = []

    def listing(name):
        return call_signatures.unmatched_listings(store, proj, [name], set()).get(name)
    for callee, asm in call_signatures.unmatched_listings(store, proj, names, matched).items():
        spans = list(call_spans(part, callee))
        counts = {len(split_args(part.clean[start:end])) for start, end in spans}
        if len(counts) != 1 or not 0 < (passed := counts.pop()) <= 4 or callee in call_signatures.prototypes(header) \
                or not processor.argument_unused(asm, f'$a{passed - 1}', listing):
            continue
        edits = []
        for start, end in spans:
            args = split_args(part.clean[start:end])
            edits.append((start + (args[-2][1] if passed > 1 else 0), end, ''))
        declared = [m for m in re.finditer(rf'\b{re.escape(callee)}\s*\(([^(){{}};]*)\)\s*;', part.clean)
                    if not part.opening < m.start() < part.end]
        parameters = split_args(declared[0][1]) if len(declared) == 1 else []
        if len(declared) > 1 or parameters and declared[0][1].strip() not in ('', 'void') and len(parameters) != passed:
            continue
        if parameters and declared[0][1].strip() not in ('', 'void'):
            at = declared[0].start(1)
            edits.append((at + (parameters[-2][1] if passed > 1 else 0), declared[0].end(1), '' if passed > 1 else 'void'))
        if child := edit(source, sorted(edits)):
            result.append((SURPLUS, child))
    return result


def dropped_argument_variants(net, proj, fn, source, header):
    """The calls that pass one argument fewer than the callee's matched definition takes, with a local or parameter
    named just before the call added: first the nearest value at every such call (each of them takes one, and alone an
    argument often changes nothing the score sees), then that with another near value at one call. A value whose kind (a number, or a
    pointer) is the parameter's comes before the others."""
    part = view(source, fn['name'])
    own = call_signatures.body(source, fn['name'])
    if not part or not own:
        return []
    here = call_signatures.prototypes(source)
    names = {c['callee'] for c in call_signatures.calls(own) if not (here.get(c['callee']) or {}).get('defined')}
    if not names:
        return []
    takes = {}
    for row in callees(net, proj, fn, source, max_source_chars=16000):
        name = row['name']
        defined = call_signatures.prototypes(row['matched_source']).get(name) or {}
        if name in names and defined.get('defined') and defined['params'] and not defined['varargs']:
            takes[name] = defined['types']
    declared = list(DECLARED.finditer(part.clean, part.opening, part.end))
    values = {hit[2]: ' '.join(hit[1].split()) for hit in declared}
    unset = {hit.start(2) for hit in declared if hit[0][-1] != '='}  # `u8 *p;` is no value yet
    signature = re.search(r'\b' + re.escape(fn['name']) + r'\s*\(([^()]*)\)\s*$', part.clean[:part.opening])
    for start, end in split_args(signature[1]) if signature else ():
        if parameter := re.fullmatch(r'\s*(.*[\s*])([A-Za-z_]\w*)\s*', signature[1][start:end], re.S):
            values.setdefault(parameter[2], ' '.join(parameter[1].split()))
    numbers = {name: call_signatures.CANON.get(kind) for name, kind in values.items()}
    choices = []  # (callee, which of its calls, the parameter's C type, [value])
    for name, types in takes.items():
        for index, (start, end) in enumerate(call_spans(part, name)):
            if len(split_args(part.clean[start:end])) != len(types) - 1:
                continue
            word = re.compile(r'[A-Za-z_]\w*')
            seen = {hit[0]: hit.start() for hit in word.finditer(part.clean, max(part.opening + 1, start - MISSING_REACH), start)
                    if hit[0] in values and hit.start() not in unset}  # the last mention of each
            wanted = types[-1]
            near = sorted(seen, key=lambda v: (bool(numbers[v]) != bool(wanted), -seen[v]))[:MISSING_CHILDREN]
            if near:
                choices.append((name, index, wanted or 'void *', near))

    def child(picked):
        made, declared = source, set()
        for name, index, ctype, value in picked:
            # the prototype takes the parameter once, however many of the callee's calls get the argument
            made = add_argument(made, fn['name'], name, index, value, ctype, header, declare=name not in declared)
            declared.add(name)
            if made is None:
                return None
        return made
    every = [(name, index, ctype, near[0]) for name, index, ctype, near in choices]
    lists = [every] + [[*(row for row in every if row[:2] != (name, index)), (name, index, ctype, value)]
                       for name, index, ctype, near in choices for value in near]
    made = [child(sorted(picked, key=lambda row: row[:2])) for picked in lists[:DROPPED_CHILDREN] if picked]
    return [(DROPPED, text) for text in dict.fromkeys(made) if text and text != source]


def variants(net, proj, fn, source, header):
    if not getattr(net, 'is_rom', lambda _: False)(proj) or len(source)+len(header) > 64000 or not fn['asm']:
        return []
    dropped = dropped_argument_variants(net, proj, fn, source, header)
    if proj['arch'] != 'mips':
        return dropped  # the rest reads MIPS assembly
    asm = net._asm_text(fn, proj)
    indexed = []
    if array_stride_repairs.ACCESS.search(source):
        indexed = array_stride_repairs.variants(source, fn['name'], header, array_stride_repairs.evidence(asm))
    if 'extern' in source and '*' in source:
        # C may still name a symbol by its imported address after a rename.
        for listing in dict.fromkeys((asm, fn['asm'])):
            code = [(False, ' '.join(line.split())) for line in mips_returns.instructions(listing)]
            groups, _ = _indexed_fields(code, separate_accesses=True)
            indexed += array_stride_repairs.global_variants(source, fn['name'], header, groups)
    return (list(dict.fromkeys(indexed))[:4] + call_variants(net, proj, fn, source, header, asm)
            + record_variants(net, proj, fn, source) + missing_argument_variants(net, proj, fn, source, header, asm)
            + surplus_argument_variants(net, proj, fn, source, header) + dropped)
