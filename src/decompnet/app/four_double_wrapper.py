"""Recover a linked four-double ABI and compose the measured result-shape rules."""
import hashlib
import re

from decomprepair import callee_contracts
from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..repairs._registry import RunError
from ..rom.match import R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16
from . import library_registry
from .callback_symbol_evidence import _offset
from .sdk_nested_formatter import _relocations

FAMILY = 'matched_four_double_wrapper'
_FACT = re.compile(r'^/\* decompdecomp four double wrapper: ([0-9a-f]{64}) \*/$', re.M)
_BODY = re.compile(
    rf'\s*f64\s+{IDENT}\s*\(\s*f64\s+(?P<arg>{IDENT})\s*\)\s*\{{\s*f64\s+(?P<result>{IDENT})\s*;\s*'
    rf'if\s*\(\s*(?P=arg)\s*!=\s*0\.0\s*\)\s*\{{\s*(?P=result)\s*=\s*(?P<callee>{IDENT})\s*'
    rf'\((?P<operands>\s*0\s*,\s*[0-9]+(?:\.[0-9]+)?[fF]\s*,\s*0\.0[fF]\s*,\s*(?P<global>{IDENT}))\s*\)'
    r'\s*/\s*4\.0\s*;\s*\}\s*else\s*\{\s*(?P=result)\s*=\s*0\.0\s*;\s*\}\s*return\s+(?P=result)\s*;\s*\}\s*',
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    body = _BODY.fullmatch(clean, *span)
    if not body:
        return None
    declarations = list(re.finditer(
        rf'^[ \t]*(?:extern[ \t]+)?f64[ \t]+{re.escape(body["callee"])}\s*'
        r'\((?P<params>M2C_UNK\s*,\s*f32\s*,\s*f32\s*,\s*f64)\)\s*;', clean[:span[0]], re.M,
    ))
    if len(declarations) != 1:
        return None
    if not re.search(rf'\bextern\s+f64\s+{re.escape(body["global"])}\s*;', clean[:span[0]]):
        return None
    return body, declarations[0].span('params')


def _linked(fn):
    raw = dict(fn).get('target')
    if not raw or len(raw) != 31 * 4:
        return None
    code = words_of(raw, True)
    # The branch delay slot forms +1.0's high word. The conditional call
    # leaves incoming fa0 alone, clears fa1, and writes the stack pairs in order.
    prefix = [0x44802800, 0x44802000, 0x27BDFFD8, 0x46246032, 0xAFBF0024, 0x45010012,
              0x3C013FF0, 0x44813800]
    setup = [0x44803000, 0x44807800, 0x44807000, 0xE7A70010, 0xE7A90018, 0xE7A8001C]
    # The call delay slot supplies the third operand's low word. The quotient
    # and fallback use separate two-word operands and join at the shared return.
    tail = [0xE7A60014, 0x3C014010, 0x44815800, 0x44805000, 0x10000004, 0x462A0083,
            0x44801800, 0x44801000, 0, 0x8FBF0024, 0x27BD0028, 0x03E00008, 0x46201006]
    if list(code[:8]) != prefix or list(code[11:17]) != setup or list(code[18:]) != tail:
        return None
    hi, first, second, jal = code[8], code[9], code[10], code[17]
    if hi >> 16 != 0x3C01 or first >> 16 != 0xC429 or second >> 16 != 0xC428 or jal >> 26 != JAL:
        return None
    base = (((hi & 0xffff) << 16) + _offset(first)) & 0xffffffff
    if base & 7 or _offset(second) != _offset(first) + 4:
        return None
    target = jump_target(jal, fn['vram'] + 68)
    if _relocations(fn) != {(32, R_MIPS_HI16): base, (36, R_MIPS_LO16): base,
                            (40, R_MIPS_LO16): base + 4, (68, R_MIPS_26): target}:
        return None
    return target, base


def _matched_abi(row, count=4):
    source = row['matched_source']
    span = find(source, row['name']) if source else None
    if not span:
        return False
    sig = re.match(
        rf'\s*(f64|double)\s+{re.escape(row["name"])}\s*\(([^()]*)\)\s*\{{',
        _blank(source[slice(*span)]),
    )
    return bool(sig and callee_contracts.signature(sig[1], sig[2], named=True) == ('f64', ('f64',) * count))


def evidence(net, store, proj, console, fn, source):
    if not console.big_endian:
        return []
    site = _site(source, fn['name'])
    linked = _linked(fn) if site else None
    if not linked:
        return []
    target, address = linked
    body, _ = site
    rows = store.all(
        'SELECT name,status,matched_source FROM functions WHERE project_id=? AND vram=? '
        'AND gone_mark IS NULL LIMIT 2', proj['id'], target,
    )
    if (len(rows) != 1 or rows[0]['name'] != body['callee'] or rows[0]['status'] != 'matched'
            or not _matched_abi(rows[0]) or net.symbols(proj['id']).resolve(body['global']) != address):
        return []
    return [f'/* decompdecomp four double wrapper: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header='', callees='', asm=''):
    if not asm or hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    site = _site(source, name)
    if not site:
        return []
    body, declaration = site
    child = edit(source, [
        (*declaration, 'f64, f64, f64, f64'),
        (*body.span('operands'), f'{body["arg"]}, 0, 1.0, {body["global"]}'),
    ])
    for rule in ('float_divisor_local_int_cast', 'ido_distinct_double_zero_call_fallback'):
        try:
            candidates = library_registry.run_rule(f'rule:{rule}', source=child, name=name, header=header, asm=asm, arch='mips')
        except RunError:
            return []
        if len(candidates) != 1 or candidates[0][0] != rule:
            return []
        _, child = candidates[0]
    return [(FAMILY, child)]
