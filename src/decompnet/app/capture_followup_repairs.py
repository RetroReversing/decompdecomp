"""Bounded hypotheses from captured successes, using existing types and callee evidence."""
import json
import re

from decomprepair import callee_contracts, callee_layout
from decomprepair.integer_repair_support import IDENT, INTEGER, edit, locals_for, split_args, view
from decomprepair.pattern_repairs import close

from ..forks.csource import _blank, find
from ..project import settings
from . import (
    boolean_callee_evidence,
    callback_symbol_evidence,
    callee_arity_evidence,
    double_call_site,
    double_wrapper_chain,
    five_double_owner_call,
    fixed_format_paired_copy,
    forwarded_message_pointer,
    four_double_wrapper,
    guarded_packet_emission,
    linked_banked_text,
    linked_halfword_bank_clear,
    linked_halfword_record_initializer,
    linked_halfword_views,
    linked_narrow_selector,
    linked_packed_selector,
    linked_packed_selector_call,
    linked_pool_ring_progress,
    linked_resource_id_calls,
    linked_text_cursor,
    linked_two_double_outputs,
    lookalike_donors,
    matched_callback_chain,
    overlay_widening_copy,
    project_nested_launcher,
    project_timer_scale,
    sdk_fixed_transform,
    sdk_nested_forward,
    split_double_wrapper,
)

FAMILIES = ('typed_clamp_load','typed_pointer_load','loop_update_order','call_postincrement','callee_buffer_extent','known_call_signature','known_call_excess_arguments',callee_arity_evidence.FAMILY,sdk_nested_forward.FAMILY,project_nested_launcher.FAMILY,project_timer_scale.FAMILY,matched_callback_chain.FAMILY,split_double_wrapper.FAMILY,double_call_site.FAMILY,callback_symbol_evidence.FAMILY,guarded_packet_emission.FAMILY,overlay_widening_copy.FAMILY,four_double_wrapper.FAMILY,double_wrapper_chain.FAMILY,fixed_format_paired_copy.FAMILY,five_double_owner_call.FAMILY,forwarded_message_pointer.FAMILY,linked_narrow_selector.FAMILY,linked_two_double_outputs.FAMILY,linked_halfword_views.FAMILY,linked_halfword_bank_clear.FAMILY,linked_halfword_record_initializer.FAMILY,linked_pool_ring_progress.FAMILY,sdk_fixed_transform.FAMILY,linked_banked_text.FAMILY,linked_packed_selector.FAMILY,linked_packed_selector_call.FAMILY,linked_text_cursor.FAMILY,linked_resource_id_calls.FAMILY)
TYPE = rf'(?:{INTEGER}|void|float|double|f32|f64|{IDENT})(?:\s*\*)*'
PARAM = re.compile(rf'\s*(?P<type>{TYPE})\s*\b(?P<name>{IDENT})\s*')
_FLOAT_PROTOTYPE = re.compile(
    rf'^[ \t]*(?:extern[ \t]+)?(?P<result>f32|float)[ \t]+(?P<name>{IDENT})'
    r'[ \t]*\((?P<params>[^(){};]*)\)[ \t]*;', re.M,
)
_LEADING_SCALAR = re.compile(rf'\s*({callee_layout.SCALAR})\s+({IDENT})[ \t]*;')
_STRAIGHT_ASSIGNMENT = re.compile(rf'\s*({IDENT})[ \t]*=[ \t]*(?![=])([^;{{}}]+);')
_LATER_DECLARATION = re.compile(
    rf'(?:^|[;{{}}])\s*(?:(?!(?:return|else)\b){IDENT}\s+)+(?:\*\s*)*{IDENT}\s*(?=[=,;\[])',
)



def _mips_callee_seed_evidence(store, project_id, names):
    """Send a bounded seed signature and the instructions that can corroborate it."""
    from .match_brief import signature

    if not names:
        return []
    rows = store.all(
        "SELECT name,seed,asm FROM functions WHERE project_id=? AND status='open' "
        'AND gone_mark IS NULL AND seed IS NOT NULL AND asm IS NOT NULL '
        'AND n_insns<=128 AND name IN (SELECT value FROM json_each(?)) ORDER BY name LIMIT 4',
        project_id, json.dumps(names),
    )
    evidence = []
    for row in rows:
        declaration = signature(row['seed'], row['name'])
        if not declaration.startswith('void ') or not row['asm']:
            continue
        # The record stays inside a comment, so existing families still see only
        # matched definitions. Strip per-instruction address comments first.
        asm = re.sub(r'/\*[^*\n]*\*/', '', row['asm'])
        if '/*' in declaration or '*/' in declaration or '/*' in asm or '*/' in asm:
            continue
        evidence.append(f'/* decompdecomp MIPS callee seed: {declaration};\n{asm}\n*/')
    return evidence


def _strip_evidence_markers(text):
    text = linked_resource_id_calls.without_facts(text)
    text = linked_halfword_bank_clear.without_facts(text)
    text = linked_halfword_record_initializer.without_facts(text)
    text = linked_pool_ring_progress.without_facts(text)
    text = linked_text_cursor.without_facts(text)
    text = linked_packed_selector_call.without_facts(text)
    text = linked_packed_selector.without_facts(text)
    text = linked_banked_text.without_facts(text)
    text = sdk_fixed_transform.without_facts(text)
    text = linked_halfword_views.without_facts(text)
    text = linked_two_double_outputs.without_facts(text)
    text = linked_narrow_selector.without_facts(text)
    text = forwarded_message_pointer.without_facts(text)
    text = five_double_owner_call.without_facts(text)
    text = fixed_format_paired_copy.without_facts(double_wrapper_chain.without_facts(text))
    text = four_double_wrapper.without_facts(overlay_widening_copy.without_facts(text))
    text = guarded_packet_emission.without_facts(callee_arity_evidence.without_markers(text))
    text = matched_callback_chain.without_facts(project_nested_launcher.without_facts(sdk_nested_forward.without_facts(text)))
    text = split_double_wrapper.without_markers(text)
    text = double_call_site.without_markers(text)
    return callback_symbol_evidence.without_markers(boolean_callee_evidence.without_markers(project_timer_scale.without_facts(text)))


def callee_evidence(net, proj, fn, source):
    """Generation-only evidence; never inserted into compiler headers or shared source."""
    from ..candidate_scope import _callee_names, callees
    if not hasattr(net,'store'):
        return ''
    rows = callees(net,proj,fn,source)
    # A byte-identical SDK routine has a stronger interface than a matched C
    # draft: two different return types can compile to the same callee bytes.
    # Fetch the immutable targets in one query and only use full-byte proofs.
    cfg = settings(proj['config'])
    names = [row['name'] for row in rows] if cfg.get('kind') == 'rom' else []
    targets = {row['name']: row for row in net.project_store(proj['id']).all(
        'SELECT name,target,size,relocs FROM functions WHERE project_id=? AND name IN (SELECT value FROM json_each(?)) '
        "AND status='matched' AND length(target)<=4096", proj['id'], json.dumps(names))} if names else {}
    from .. import consoles
    from .sdk_assembly import known_function_identity
    console = consoles.of(cfg) if cfg.get('kind') == 'rom' else None
    parts = []
    for row in rows:
        text = row['matched_source'] or ''
        span = find(text,row['name']) if text else None
        text = text[span[0]:span[1]] if span else ''
        target = targets.get(row['name'])
        proof = known_function_identity(console, cfg, target) if target else None
        if proof and proof.get('name') == row['name'] and proof.get('return_type') in ('s8', 'u8', 's16', 'u16'):
            text = re.sub(r'^(\s*(?:static\s+)?)(?:s8|u8|s16|u16|s32|u32|int|unsigned\s+int)\b',
                          lambda hit, result=proof['return_type']: hit[1] + result, text, count=1)
        if text and sum(map(len,parts))+len(text) <= 32000:
            parts.append(_strip_evidence_markers(text))
    insns = dict(fn).get('n_insns') or 0
    if dict(proj).get('arch') == 'mips' and 0 < insns <= 128:
        # Only short callers can currently use this evidence. A machine seed is
        # lower confidence than matched C, even when its arguments are observed.
        unmatched = sorted(set(_callee_names(fn, source)) - {row['name'] for row in rows})
        store = net.project_store(proj['id'])
        records = _mips_callee_seed_evidence(store, proj['id'], unmatched) if insns <= 64 else []
        if console and '-mabi=eabi' not in (console.as_flags or ()) and unmatched:
            records += callee_arity_evidence.evidence(store, proj['id'], console.big_endian, fn, unmatched, source)
            records += sdk_nested_forward.evidence(store, proj, cfg, console, fn, source, net)
            records += project_nested_launcher.evidence(net, store, proj, console, fn, source)
            records += project_timer_scale.evidence(net, store, proj, console, fn, source)
            records += matched_callback_chain.evidence(net, store, proj, console, fn, source)
        if console and '-mabi=eabi' not in (console.as_flags or ()):
            records += split_double_wrapper.evidence(net, proj, fn, source, rows)
            records += double_call_site.evidence(net, proj, fn, source, rows)
            records += callback_symbol_evidence.evidence(net, proj, fn, source)
            records += guarded_packet_emission.evidence(net, proj, console, fn, source)
            records += overlay_widening_copy.evidence(net, proj, console, fn, source)
            records += four_double_wrapper.evidence(net, store, proj, console, fn, source)
            records += double_wrapper_chain.evidence(net, store, proj, console, fn, source)
            records += fixed_format_paired_copy.evidence(net, store, proj, cfg, console, fn, source)
            records += forwarded_message_pointer.evidence(net, store, proj, cfg, console, fn, source)
            records += linked_narrow_selector.evidence(net, store, proj, console, fn, source)
            records += linked_two_double_outputs.evidence(store, proj, console, fn, source)
            records += linked_halfword_views.evidence(net, store, proj, console, fn, source)
            records += boolean_callee_evidence.evidence(store, proj['id'], fn, source, unmatched, console.big_endian)
        if console and cfg.get('kind') == 'rom' and '-mabi=eabi' not in (console.as_flags or ()):
            records += sdk_fixed_transform.evidence(store, proj, cfg, console, fn, source)
            records += linked_banked_text.evidence(net, store, proj, cfg, console, fn, source)
            records += linked_packed_selector.evidence(store, proj, cfg, console, fn, source)
            records += linked_packed_selector_call.evidence(net, store, proj, cfg, console, fn, source)
            records += linked_text_cursor.evidence(net, store, proj, console, fn, source)
            records += linked_resource_id_calls.evidence(store, proj, console, fn, source)
            records += linked_halfword_bank_clear.evidence(net, proj, console, fn, source)
            records += linked_halfword_record_initializer.evidence(net, proj, console, fn, source)
            records += linked_pool_ring_progress.evidence(net, proj, console, fn, source)
        for item in records:
            if sum(map(len, parts)) + len(item) <= 32000:
                parts.append(item)
    if console and dict(proj).get('arch') == 'mips' and 0 < insns <= 192 and '-mabi=eabi' not in (console.as_flags or ()):
        records = five_double_owner_call.evidence(net.project_store(proj['id']), proj, console, fn, source)
        parts.extend(item for item in records if sum(map(len, parts)) + len(item) <= 32000)
    if cfg.get('kind') == 'rom' and (alike := lookalike_donors.evidence(net, proj, fn)):
        parts.append(_strip_evidence_markers(alike))
    return '\n'.join(parts)


def definitions(context):
    """Plain C definitions with explicit named parameters; ambiguous definitions are excluded."""
    clean = _blank(context)
    result = {}
    for hit in re.finditer(rf'\b({IDENT})\s*\(([^(){{}};]*)\)\s*{{', clean):
        if hit[1] in {'if','for','while','switch'}:
            continue
        end = close(clean,hit.end()-1,'{','}')
        params = [PARAM.fullmatch(hit[2][a:b]) for a,b in split_args(hit[2])]
        if not end or not params or not all(params) or '...' in hit[2]:
            continue
        item = ([(p['type'].strip(),p['name']) for p in params],clean[hit.end():end-1])
        result[hit[1]] = item if hit[1] not in result else None
    return {k:v for k,v in result.items() if v}


def member_type(part, header, expression):
    records = {}
    combined = _blank(header+'\n'+part.source[:part.opening])
    for hit in re.finditer(rf'\btypedef\s+struct(?:\s+{IDENT})?\s*{{([^{{}}]*)}}\s*({IDENT})\s*;',combined):
        if hit[2] in records:
            records[hit[2]] = {}
            continue
        fields = {}
        for field in re.finditer(rf'(?:^|(?<=;))\s*({TYPE})\s*\b({IDENT})\s*;',hit[1]):
            fields[field[2]] = field[1].strip()
        records[hit[2]] = fields
    bits = re.split(r'\s*->\s*',expression)
    declarations = list(re.finditer(rf'\b({IDENT})\s*\*\s*{re.escape(bits[0])}\b',part.clean))
    if len(declarations)!=1:
        return None
    typ = declarations[0][1]+'*'
    for member in bits[1:]:
        if not typ.endswith('*'):
            return None
        typ = records.get(typ[:-1].strip(),{}).get(member)
        if typ is None:return None
    return typ


def _initialized_float_read(part, name, call_at):
    """A plain float automatic assigned in the unconditional entry statements."""
    escaped = re.escape(name)
    body = part.body
    if re.search(r'\b(?:goto|switch|for|while|do|typedef|setjmp|longjmp|__attribute__|__declspec__|typeof)\b', body):
        return False
    declarations = {}
    pos = 0
    while declaration := _LEADING_SCALAR.match(body, pos):
        declarations[declaration[2]] = declaration[1]
        pos = declaration.end()
    if declarations.get(name) not in ('f32', 'float'):
        return False
    later = body[pos:]
    if _LATER_DECLARATION.search(later) or re.search(rf'&\s*\(*\s*{escaped}\b', later):
        return False
    entry = body[:call_at - part.opening - 1]
    while assignment := _STRAIGHT_ASSIGNMENT.match(entry, pos):
        if assignment[1] == name:
            return not re.search(rf'\b{escaped}\b', assignment[2])
        pos = assignment.end()
    return False


def _stale_float_local_edits(part, callee, header, callees, args, start, opening, end):
    """Keep the matched unary float ABI when the extra actual is a dead read."""
    if len(args) != 2 or not re.fullmatch(IDENT, args[1]):
        return []
    ref = re.compile(rf'\b{re.escape(callee)}\b')
    if ref.search(_blank(header)) or len(ref.findall(part.clean)) != 2:
        return []
    declarations = [p for p in _FLOAT_PROTOTYPE.finditer(part.clean, 0, part.opening) if p['name'] == callee]
    if len(declarations) != 1:
        return []
    proto = declarations[0]
    if callee_contracts.signature(proto['result'], proto['params'], named=False) != ('f32', ('f32', 'f32')):
        return []
    span = find(callees, callee)
    if not span:
        return []
    definition = re.match(rf'\s*(f32|float)\s+{re.escape(callee)}\s*\(([^()]*)\)\s*{{',
                          _blank(callees[span[0]:span[1]]))
    if not definition or callee_contracts.signature(definition[1], definition[2], named=True) != ('f32', ('f32',)):
        return []
    if not _initialized_float_read(part, args[1], start):
        return []
    kept_formal, _ = split_args(proto['params'])
    kept_actual, _ = split_args(part.clean[opening + 1:end - 1])
    return [(proto.start('params') + kept_formal[1], proto.end('params'), ''),
            (opening + 1 + kept_actual[1], end - 1, '')]


def variants(source, name, header='', callees='', _masked=False, *, asm=''):
    ring_fill = linked_pool_ring_progress.variants(source, name, header, callees)
    if ring_fill:
        return ring_fill
    record_init = linked_halfword_record_initializer.variants(source, name, header, callees)
    if record_init:
        return record_init
    bank_clear = linked_halfword_bank_clear.variants(source, name, header, callees)
    if bank_clear:
        return bank_clear
    resource_calls = linked_resource_id_calls.variants(source, name, header, callees)
    if resource_calls:
        return resource_calls
    text_cursor = linked_text_cursor.variants(source, name, header, callees, asm)
    if text_cursor:
        return text_cursor
    packed_call = linked_packed_selector_call.variants(source, name, header, callees)
    if packed_call:
        return packed_call
    packed_selector = linked_packed_selector.variants(source, name, header, callees)
    if packed_selector:
        return packed_selector
    banked_text = linked_banked_text.variants(source, name, header, callees)
    if banked_text:
        return banked_text
    fixed_transform = sdk_fixed_transform.variants(source, name, header, callees)
    if fixed_transform:
        return fixed_transform
    halfword_views = linked_halfword_views.variants(source, name, callees)
    if halfword_views:
        return halfword_views
    double_outputs = linked_two_double_outputs.variants(source, name, callees)
    if double_outputs:
        return double_outputs
    selector = linked_narrow_selector.variants(source, name, header, callees, asm)
    if selector:
        return selector
    message = forwarded_message_pointer.variants(source, name, callees)
    if message:
        return message
    five = five_double_owner_call.variants(source, name, callees)
    if five:
        return five
    fixed_format = fixed_format_paired_copy.variants(source, name, header, callees, asm)
    if fixed_format:
        return fixed_format
    chain = double_wrapper_chain.variants(source, name, header, callees)
    if chain:
        return chain
    four_double = four_double_wrapper.variants(source, name, header, callees, asm)
    if four_double:
        return four_double
    widening = overlay_widening_copy.variants(source, name, header, callees)
    if widening:
        return widening
    packet = guarded_packet_emission.variants(source, name, header, callees, asm)
    if packet:
        return packet
    part = view(source,name)
    context = header+'\n'+source+'\n'+callees
    if not part or re.search(r'\b(?:volatile|restrict|asm|__asm__|union)\b',_blank(context)):
        return []
    from decomprepair.pointer_pair_repairs import qualified_types
    if qualified_types(_blank(context)) & set(re.findall(IDENT,part.clean)):
        return []
    if re.search(r'^\s*#',_blank(context),re.M):
        if _masked:return []
        plain_source = sdk_nested_forward.ordinary_source(source)
        if plain_source != source:
            ordinary = header+'\n'+plain_source+'\n'+callees
            if not re.search(r'^\s*#', _blank(ordinary), re.M):
                return (callee_arity_evidence.variants(source, part, name, header, callees)
                        + sdk_nested_forward.variants(source, part, name, header, callees)
                        + project_nested_launcher.variants(source, part, name, header, callees)
                        + callback_symbol_evidence.variants(source, name, header, callees, part))
        from decomprepair import macro_repairs
        pointer_tails = callee_arity_evidence.minimal_prelude_pointer_tails(source, part, name, header, callees)
        safe_header,_,_ = macro_repairs.prepare(header+'\n'+callees)
        if safe_header is None:return pointer_tails
        abi = '\n'.join((callee_arity_evidence.markers(callees), split_double_wrapper.markers(callees),
                         double_call_site.markers(callees), boolean_callee_evidence.markers(callees)))
        masked = macro_repairs.variants(source,name,lambda text:variants(text,name,safe_header,abi,True),header+'\n'+callees)
        return pointer_tails + [item for item in masked if item not in pointer_tails]
    out = (boolean_callee_evidence.variants(source, name, header, callees, part)
           + callee_arity_evidence.variants(source, part, name, header, callees)
           + sdk_nested_forward.variants(source, part, name, header, callees)
           + project_nested_launcher.variants(source, part, name, header, callees)
           + project_timer_scale.variants(source, name, header, callees)
           + split_double_wrapper.variants(source, name, header, callees)
           + double_call_site.variants(source, name, header, callees)
           + callback_symbol_evidence.variants(source, name, header, callees, part))
    def add(family, edits):
        proposal = edit(source,edits)
        if proposal != source and (family,proposal) not in out:
            out.append((family,proposal))
    # Preserve the actual field type; evaluate the ordinary field once at this point.
    scalar = {d['name']:d for d in locals_for(part)}
    clamp = re.compile(rf'\bif\s*\(\s*(?P<v>{IDENT})\s*(?P<op><|>)\s*(?P<field>{IDENT}\s*->\s*{IDENT}(?:\s*->\s*{IDENT})*)\s*\)\s*(?P=v)\s*=\s*(?P=field)\s*;')
    for hit in list(clamp.finditer(part.clean,part.opening,part.end))[:3]:
        if hit['v'] not in scalar or '__repair_field' in source:
            continue
        field_type = member_type(part,header,hit['field'])
        if not field_type or not re.fullmatch(INTEGER,field_type):
            continue
        # Insert only at a statement boundary, leaving the original control flow in place.
        prefix = part.clean[part.opening+1:hit.start()].rstrip()
        if prefix and prefix[-1] not in ';{}':
            continue
        add(FAMILIES[0],[(part.opening+1,part.opening+1,f'\n{field_type} __repair_field;'),
                        (hit.start(),hit.end(),f'__repair_field = {hit["field"]}; if ({hit["v"]} {hit["op"]} __repair_field) {hit["v"]} = __repair_field;')])
    # Stage a typed record pointer once, in a lexical block which cannot carry it across a call/loop.
    pointer = re.compile(rf'\b(?P<type>{IDENT})\s*\*\s*(?P<var>{IDENT})\s*;')
    for decl in list(pointer.finditer(part.clean,part.opening+1,part.end))[:8]:
        typ,var = decl['type'],decl['var']
        if re.search(rf'\b{re.escape(typ)}\b',_blank(header+source[:part.opening])) is None:
            continue
        pattern = re.compile(rf'(?<=[;{{}}])\s*{var}\s*=\s*&\s*(?P<base>{IDENT})\s*->\s*(?P<field>{IDENT})\s*\[\s*(?P<index>{IDENT})\s*\]\s*;')
        for hit in list(pattern.finditer(part.clean,decl.end(),part.end))[:2]:
            if re.sub(r'\s+','',member_type(part,header,hit['base']+'->'+hit['field']) or '') != typ+'*' or '__repair_list' in source:
                continue
            assignment = f'{{ {typ} *__repair_list = {hit["base"]}->{hit["field"]}; {var} = &__repair_list[{hit["index"]}]; }}'
            add(FAMILIES[1],[(hit.start(),hit.end(),assignment)])
    # Two independent unescaped local induction updates can be emitted in either comma order.
    local_names = set(scalar)
    signature = part.clean[:part.opening]
    local_names |= set(re.findall(rf'\*\s*({IDENT})\s*(?=[,)])',signature))
    local_names |= set(re.findall(rf'\*\s*({IDENT})\s*;',part.body))
    for hit in re.finditer(rf'\bfor\s*\([^;{{}}]*;[^;{{}}]*;\s*({IDENT})\+\+\s*,\s*({IDENT})\+\+\s*\)',part.clean[part.opening:part.end]):
        a,b=hit[1],hit[2]
        if a==b or not {a,b}<=local_names or any(re.search(rf'&\s*{v}\b',part.body) for v in (a,b)):
            continue
        start=part.opening+hit.start(1);end=part.opening+hit.end(2)+2
        add(FAMILIES[2],[(start,end,f'{b}++, {a}++')])
    # Exactly one simple pointer argument, then increment that same unescaped local after the call.
    call_inc = re.compile(rf'(?<=[;{{}}])\s*(?P<dest>\*\s*{IDENT}(?:\+\+)?)\s*=\s*(?P<call>{IDENT})\(\s*(?P<p>{IDENT})\s*\)\s*;\s*(?P=p)\+\+\s*;')
    for hit in list(call_inc.finditer(part.clean,part.opening,part.end))[:3]:
        p=hit['p'];dest=hit['dest'].replace(' ','')
        dest_name=dest.lstrip('*').removesuffix('++')
        if p not in local_names or dest_name not in local_names or any(re.search(rf'&\s*\(*\s*{v}\b',part.body) for v in (p,dest_name)) or re.search(rf'\b{p}\b',dest):
            continue
        # Preserve destination update timing by spelling it after the call assignment.
        tail = ''
        if dest.endswith('++'):
            dest=dest[:-2];tail=dest[1:]+'++;'
        add(FAMILIES[3],[(hit.start(),hit.end(),f'{dest} = {hit["call"]}({p}++); {tail}')])
    known = definitions(context)
    from decomprepair.repair_preflight import _PROTO
    for call in re.finditer(rf'\b({IDENT})\s*\(',part.clean[part.opening+1:part.end-1]):
        callee=call[1]
        if callee==name or callee not in known or len(re.findall(rf'\b{callee}\s*\(',part.body))!=1:
            continue
        start=part.opening+1+call.start();opening=part.opening+call.end();end=close(part.clean,opening)
        if not end:
            continue
        args=[source[opening+1+a:opening+1+b].strip() for a,b in split_args(part.clean[opening+1:end-1])]
        params,body=known[callee]
        # A contiguous, constant-index write footprint is evidence for the actual pointed-to object's extent.
        for index,arg in enumerate(args):
            if index>=len(params) or not re.fullmatch(r'&\s*'+IDENT,arg):
                continue
            var=arg.lstrip('&').strip();matches=list(re.finditer(rf'\b({callee_layout.SCALAR})\s+{var}\s*;',part.body))
            if len(matches)!=1 or re.search(rf'\b(?:sizeof|typeof)\s*\(?\s*{var}\b',part.body):
                continue
            typ,param=params[index]
            aliases = {'f32':'float', 'f64':'double'}
            pointee = re.sub(r'\s+', '', typ)
            source_type = matches[0][1]
            if not pointee.endswith('*') or aliases.get(pointee[:-1], pointee[:-1]) != aliases.get(source_type, source_type):
                if pointee != re.sub(r'\s+', '', source_type+'*'):
                    continue
            extent = callee_layout.extent(body, param)
            if extent is None:
                continue
            if re.search(rf'(?:\.|->)\s*{var}\b|\bgoto\s+{var}\b|\b{var}\s*:',part.body):continue
            occurrences=list(re.finditer(rf'\b{var}\b',part.body));address_uses=list(re.finditer(rf'&\s*\(*\s*{var}\b',part.body))
            if len(address_uses)!=1 or re.search(rf'\b(?:volatile|register)\s+[^;]*\b{var}\b',part.body):
                continue
            decl=matches[0];base=part.opening+1
            edits=[(base+decl.start(),base+decl.end(),f'{decl[1]} {var}[{extent}];')]
            for use in occurrences:
                if decl.start()<=use.start()<decl.end():continue
                pos=base+use.start()
                if part.clean[:pos].rstrip().endswith('&'):
                    amp=part.clean.rfind('&',0,pos);edits.append((amp,base+use.end(),var))
                else:edits.append((pos,base+use.end(),var+'[0]'))
            add(FAMILIES[4],edits)
        stale_float = _stale_float_local_edits(part, callee, header, callees, args, start, opening, end)
        if stale_float:
            add(FAMILIES[6], stale_float)
        # A matched callee definition, not a score or guessed prototype, establishes arity.
        # Literal trailing arguments have no reads or side effects.
        prototypes=[p for p in _PROTO.finditer(part.clean[:part.opening]) if p[1]==callee]
        if (len(prototypes)==1 and len(args)>len(params) and len(params)<=8
            and not re.search(rf'^\s*#\s*define\s+{callee}\b',header+'\n'+source,re.M)
            and not re.search(rf'\b{callee}\b(?!\s*\()',part.body)):
            proto=prototypes[0]
            normalize=lambda t: re.sub(r'\s+','',t).replace('s32','int').replace('u32','unsignedint')
            declared=[proto[2][a:b].strip() for a,b in split_args(proto[2])]
            def type_only(text):
                named=PARAM.fullmatch(text)
                return named['type'] if named else text
            if (len(declared)==len(args) and all((normalize(t)==normalize(p[0]) or normalize(type_only(t))==normalize(p[0])) for t,p in zip(declared,params))
                and all(re.fullmatch(r'-?(?:0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*',a) for a in args[len(params):])
                and not re.search(rf'\b{re.escape(callee)}\b(?!\s*\()',part.clean[proto.end():part.opening])):
                add(FAMILIES[6],[(opening+1,end-1,', '.join(args[:len(params)])),
                                  (proto.start(2),proto.end(2),', '.join(t+' '+p for t,p in params))])
        # Canonical named formals provide missing arguments only when the incoming caller parameter has that name/type.
        prototypes=[p for p in _PROTO.finditer(part.clean[:part.opening]) if p[1]==callee]
        if len(prototypes)!=1 or len(args)>=len(params) or len(params)>8 or any(re.search(r'\+\+|--|(?<![=!<>])=(?!=)|\b'+IDENT+r'\s*\(',a) for a in args):
            continue
        signature=part.clean[find(source,name)[0]:part.opening]
        caller=re.search(r'\(([^()]*)\)\s*$',signature)
        caller_params=[PARAM.fullmatch(caller[1][a:b]) for a,b in split_args(caller[1])] if caller else []
        available={p['name']:p['type'].strip() for p in caller_params if p}
        def normalized(typ):
            return re.sub(r'\s+','',typ).replace('s32','int').replace('u32','unsignedint').replace('f32','float').replace('s16','short').replace('u16','unsignedshort')
        def compatible(actual,expected):
            return actual is not None and (normalized(actual)==normalized(expected) or (normalized(expected)=='void*' and actual.endswith('*')))
        def argument_type(arg, available=available):
            if arg in available:return available[arg]
            if arg.startswith('*') and arg[1:] in available and available[arg[1:]].endswith('*'):
                return available[arg[1:]][:-1].strip()
            return None
        count=len(params)-len(args)
        if not all(compatible(argument_type(arg),typ) for arg,(typ,_) in zip(args,params[count:])):
            continue
        prefix=[]
        for typ,param in params[:count]:
            choices=[n for n,t in available.items() if compatible(t,typ)]
            if param in choices:
                prefix.append(param)
            elif len(choices)==1:
                prefix.append(choices[0])
            else:break
        else:
            proto=prototypes[0]
            add(FAMILIES[5],[(opening+1,end-1,', '.join(prefix+args)),
                             (proto.start(2),proto.end(2),', '.join(t+' '+p for t,p in params))])
    return list(dict.fromkeys(out))[:16]
