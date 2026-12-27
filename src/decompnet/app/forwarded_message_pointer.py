"""Retype a descriptor address passed through a verified message wrapper."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import JAL, fields, jump_target
from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..rom.match import R_MIPS_26, R_MIPS_HI16
from .callback_symbol_evidence import _link_pair, _unchanged, _word
from .sdk_nested_formatter import _relocations
from .sdk_nested_forward import _verified_sdk

FAMILY = 'verified_forwarded_message_pointer'
_FACT = re.compile(r'^/\* decompdecomp forwarded message pointer: ([0-9a-f]{64}) \*/$', re.M)
_CALL = re.compile(
    rf'\b(?P<wrapper>{IDENT})\((?P<cast>\(s32\)[ \t]*)&(?P<table>{IDENT})\[(?P<index>{IDENT})\]\);'
)
_PROTO = r'(?m)^[ \t]*(?:extern[ \t]+)?void {wrapper}\((?P<arg>s32)\);'
_REGISTER_COPY = (0x21, 0x25)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    if not span:
        return None
    clean = _blank(source)
    signature = re.match(rf'void\s+{re.escape(name)}\(s32 (?P<index>{IDENT})\)\s*\{{', clean[slice(*span)])
    calls = list(_CALL.finditer(clean, *span))
    if not signature or len(calls) != 1 or calls[0]['index'] != signature['index']:
        return None
    call = calls[0]
    body = clean[slice(*span)]
    index = call['index']
    mutation = rf'(?:(?:\+\+|--|&)\s*{index}\b|\b{index}\s*(?:(?:<<|>>|[+*/&|^-])?=(?!=)|\+\+|--))'
    if len(re.findall(rf'\b{call["wrapper"]}\b', body)) != 1 or re.search(mutation, body):
        return None
    prefix = clean[:span[0]]
    prototypes = list(re.finditer(_PROTO.format(wrapper=call['wrapper']), prefix))
    arrays = list(re.finditer(rf'(?m)^extern (?P<record>{IDENT}) {call["table"]}\[\];', prefix))
    if len(prototypes) != 1 or len(arrays) != 1:
        return None
    record = arrays[0]['record']
    declaration = re.search(
        rf'\btypedef struct {record}\s*\{{\s*u8 \*{IDENT};\s*(?:u32 {IDENT};\s*){{3}}s16 {IDENT};\s*\}}\s*{record};',
        prefix,
    )
    if not declaration:
        return None
    return call, prototypes[0].span('arg')


def _wrapper_uses_message(row, sdk_address, queue_address, queue):
    source = row['matched_source']
    span = find(source, row['name']) if source else None
    if not span or row['status'] != 'matched':
        return False
    source = _blank(source[slice(*span)])
    if not re.fullmatch(
            rf'\s*void {row["name"]}\((?:s32|void \*)[ \t]*(?P<message>{IDENT})\)\s*\{{\s*'
            rf'osSendMesg\(&{queue},[ \t]*(?P=message),[ \t]*1\);\s*\}}\s*', source):
        return False
    words = words_of(row['target'] or b'', True)
    if len(words) != 11:
        return False
    relocs = _relocations(row)
    stack = words[0] & 0xFFFF
    size = (-stack) & 0xFFFF
    ra = words[2] & 0xFFFF
    return (
        0x18 <= size <= 0x40 and size % 8 == 0 and ra == size - 4
        and words[0] == _word(9, 29, 29, -size)
        and fields(words[1])[:4] == (0, 4, 0, 5) and words[1] & 63 in _REGISTER_COPY
        and words[2] == _word(0x2B, 29, 31, ra)
        and _link_pair(words, relocs, 3, 4) == (4, queue_address)
        and words[5] >> 26 == JAL and jump_target(words[5], row['vram'] + 20) == sdk_address
        and relocs.get((20, R_MIPS_26)) == sdk_address
        and words[6:] == [_word(9, 0, 6, 1), _word(0x23, 29, 31, ra), _word(9, 29, 29, size), 0x03E00008, 0]
    )


def _caller_passes_element(fn, wrapper, table):
    words = words_of(fn['target'] or b'', True)
    if len(words) < 9:
        return False
    relocs = _relocations(fn)
    pair = _link_pair(words, relocs, 2, 3)
    if not pair or pair[1] != table:
        return False
    table_reg = pair[0]
    product = fields(words[0])[3]
    if (product in (0, 4, 5, table_reg) or table_reg in (4, 5)
            or words[0] != ((4 << 16) | (product << 11) | (2 << 6))
            or fields(words[1]) != (0, product, 4, product, 0x21)
            or words[4] != ((product << 16) | (product << 11) | (2 << 6))
            or fields(words[5]) != (0, product, table_reg, 5, 0x21)):
        return False
    calls = [index for index, word in enumerate(words) if word >> 26 == JAL]
    if len(calls) != 1:
        return False
    index = calls[0]
    if not 6 < index < len(words) - 1:
        return False
    return (
        jump_target(words[index], fn['vram'] + 4 * index) == wrapper
        and relocs.get((4 * index, R_MIPS_26)) == wrapper
        and _unchanged(words[6:index], 5)
        and fields(words[index + 1])[:4] == (0, 5, 0, 4)
        and words[index + 1] & 63 in _REGISTER_COPY
    )


def evidence(net, store, proj, cfg, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    call, _ = site
    rows = store.all(
        'SELECT id,name,vram,status,size,target,relocs,meta,matched_source,rom_offset,unit '
        'FROM functions WHERE project_id=? AND name IN (?,?) AND gone_mark IS NULL LIMIT 3',
        proj['id'], call['wrapper'], 'osSendMesg',
    )
    by_name = {row['name']: row for row in rows}
    if len(rows) != 2 or set(by_name) != {call['wrapper'], 'osSendMesg'}:
        return []
    wrapper, sdk = by_name[call['wrapper']], by_name['osSendMesg']
    if not _verified_sdk(proj, cfg, sdk, 'osSendMesg'):
        return []
    symbols = net.symbols(proj['id'])
    table = symbols.resolve(call['table'])
    if not table or not _caller_passes_element(fn, wrapper['vram'], table):
        return []
    relocs = _relocations(wrapper)
    queue_address = relocs.get((12, R_MIPS_HI16))
    if not queue_address:
        return []
    queue, offset = symbols.name_at(queue_address)
    if offset or not re.fullmatch(IDENT, queue) or symbols.resolve(queue) != queue_address:
        return []
    if not _wrapper_uses_message(wrapper, sdk['vram'], queue_address, queue):
        return []
    return [f'/* decompdecomp forwarded message pointer: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, callees=''):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (site := _site(source, name)):
        return []
    call, prototype = site
    return [(FAMILY, edit(source, [(*prototype, 'void *'), (*call.span('cast'), '')]))]
