"""Propose a narrow MIPS o32 wrapper contract using both sides of its calls."""

import re

from decomprepair import callee_contracts
from decomprepair.integer_repair_support import IDENT, edit

from ..arch.mips import _mips_uses, fields
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank, find
from . import xref_evidence

FAMILY = 'split_double_wrapper_contract'
_WORDS = 15
_MARKER = re.compile(rf'^/\* decompdecomp MIPS split double wrapper: ({IDENT}) \*/$', re.M)
_DRAFT = re.compile(
    rf'(?P<ret>(?:static\s+)?void)\s+{IDENT}\s*\(\s*(?P<record>{IDENT})\s*\*\s*(?P<out>{IDENT})\s*,'
    rf'\s*(?P=record)\s*\*\s*(?P<in>{IDENT})\s*\)\s*{{\s*f32\s+(?P<value>{IDENT})\s*;\s*'
    rf'(?P=value)\s*=\s*(?P<callee>{IDENT})\s*\(\s*(?P=in)\s*->\s*(?P<first>{IDENT})\s*,'
    rf'\s*(?P=in)\s*->\s*(?P<second>{IDENT})\s*\)\s*;\s*'
    rf'(?P=out)\s*->\s*(?P=second)\s*=\s*(?P=value)\s*;\s*}}',
)


def without_markers(source):
    return _MARKER.sub('', source)


def markers(callees):
    return '\n'.join(hit[0] for hit in _MARKER.finditer(callees))


def _jumps_to(word, address, target):
    return word >> 26 == 3 and (((address + 4) & 0xF0000000) | ((word & 0x03FFFFFF) << 2)) == target


def _leads_to_callee(fn, callee, big_endian):
    code = fn['target']
    if not code or len(code) != _WORDS * 4:
        return False
    words = words_of(code, big_endian)
    frame = -(words[0] & 0x7FFF) + (words[0] & 0x8000)
    saved_out = (words[7] >> 16) & 31
    # The only writes before JAL save the frame and load both halves from a1.
    # a2/a3 therefore arrive at the downstream callee with their entry values.
    return (words[0] >> 16 == 0x27BD and 24 <= frame <= 256 and frame % 8 == 0
            and words[1:5] == [0xAFBF0000 | (frame - 4), 0xAFA40000 | frame, 0xC4AC0004, 0xC4AD0000]
            and _jumps_to(words[5], fn['vram'] + 20, callee['vram'])
            and 0 < saved_out < 29 and words[6:9] == [0, 0x8FA00000 | (saved_out << 16) | frame, 0]
            and words[9:15] == [0xE4010000 | (saved_out << 21), 0xE4000004 | (saved_out << 21),
                                0x8FBF0000 | (frame - 4), 0x27BD0000 | frame, JR_RA, 0])


def _flow(word):
    op, rs, _, _, funct = fields(word)
    return (op in (1, 2, 3, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17)
            or op == 0x11 and rs == 8 or op == 0 and funct in (8, 9, 0x0C, 0x0D))


def _fifth_slot_store(word):
    return word & 0xFFE0FFFF == 0xAFA00010


def _witnesses_fifth_word(words, call):
    delay = words[call + 1]
    if _fifth_slot_store(delay):
        return True
    if _flow(delay) or _mips_uses(delay) is None:
        return False
    for at in range(call - 1, max(-1, call - 9), -1):
        word = words[at]
        uses = _mips_uses(word)
        if _flow(word) or uses is None or 29 in uses[1]:
            break
        if _fifth_slot_store(word):
            return at == 0 or not _flow(words[at - 1])
    return False


def _aligned_stack_call(words, call, frame):
    a2, constant, a3, fifth, out, _, inp = words[call - 5:call + 2]
    fifth_register = (constant >> 16) & 31
    out_offset, in_offset = out & 0xFFFF, inp & 0xFFFF
    return ((a2 >> 26, (a2 >> 16) & 31) == (0x21, 6)
            and (a3 >> 26, (a3 >> 16) & 31) == (0x25, 7)
            and constant >> 21 == 0x120 and fifth_register in (2, 3, *range(8, 26))
            and fifth == (0xAFA00010 | (fifth_register << 16))
            and out >> 16 == 0x27A4 and inp >> 16 == 0x27A5
            and all(0x18 <= offset <= frame - 8 and offset % 8 == 0 for offset in (out_offset, in_offset))
            and out_offset != in_offset)


def _caller_evidence(caller, wrapper, big_endian):
    # Check every linked call for the fifth slot and count stronger stack witnesses.
    words = words_of(caller['target'] or b'', big_endian)
    sites = [i for i, word in enumerate(words) if _jumps_to(word, caller['vram'] + 4 * i, wrapper)]
    if not sites or any(i + 1 >= len(words) or not _witnesses_fifth_word(words, i) for i in sites):
        return False, False
    frames = [(i, 0x10000 - (word & 0xFFFF)) for i, word in enumerate(words[:min(16, sites[0])])
              if word >> 16 == 0x27BD and word & 0x8000]
    if len(frames) != 1:
        return True, False
    frame_at, frame = frames[0]
    if not 0x20 <= frame < 0x8000 or frame % 8:
        return True, False
    for call in sites:
        if call < frame_at + 6:
            continue
        if any(29 in uses[1] for word in words[frame_at + 1:call] if (uses := _mips_uses(word)) is not None):
            continue
        if _aligned_stack_call(words, call, frame):
            return True, True
    return True, False

def _reads_forwarded_words(callee, big_endian):
    pending = {6, 7}
    # Require both initial reads in a straight-line entry prefix.
    for word in words_of((callee['target'] or b'')[:128], big_endian):
        if _flow(word):
            return False
        uses = _mips_uses(word)
        if uses is None:
            return False
        reads, writes = uses
        pending -= reads
        if not pending:
            return True
        if pending & writes:
            return False
    return False


def evidence(net, proj, fn, source, matched):
    """Record a generation-only fact after verifying both sources of ABI evidence."""
    fn = dict(fn)
    if not dict(proj).get('big_endian'):
        return []
    if fn.get('n_insns') != _WORDS or not fn.get('target') or not hasattr(net, 'xrefs'):
        return []
    name = fn['name']
    span = find(source, name)
    draft = _DRAFT.fullmatch(_blank(source)[span[0]:span[1]].strip()) if span else None
    if not draft:
        return []
    callee_name = draft['callee']
    matching = [row for row in matched if row['name'] == callee_name]
    if len(matching) != 1:
        return []
    saved = _blank(matching[0]['matched_source'] or '')
    span = find(saved, callee_name)
    signature = re.match(rf'^\s*f64\s+{re.escape(callee_name)}\s*\(([^()]*)\)\s*{{', saved[span[0]:span[1]]) if span else None
    if not signature or callee_contracts.signature('f64', signature[1], named=True) != ('f64', ('f64', 's32', 's32')):
        return []
    rows = net.project_store(proj['id']).all(
        "SELECT name,vram,target,status FROM functions WHERE project_id=? AND name=? AND gone_mark IS NULL LIMIT 2",
        proj['id'], callee_name,
    )
    big_endian = bool(proj['big_endian'])
    if (len(rows) != 1 or rows[0]['status'] != 'matched' or not _leads_to_callee(fn, rows[0], big_endian)
            or not _reads_forwarded_words(rows[0], big_endian)):
        return []
    refs = net.xrefs(proj, fn)
    addresses = sorted(set(refs.get('called_by', {}).get(fn['vram'], ())))
    if not 2 <= len(addresses) <= 6:
        return []
    aligned = 0
    for address in addresses:
        row = xref_evidence.row(net, proj, refs, address)
        if not row:
            return []
        fifth, stack_buffers = _caller_evidence(row, fn['vram'], big_endian)
        if not fifth:
            return []
        aligned += stack_buffers
    if aligned < 2:
        return []
    return [f'/* decompdecomp MIPS split double wrapper: {callee_name} */']


def variants(source, name, header, callees):
    known = set(_MARKER.findall(callees))
    if not known:
        return []
    clean = _blank(source)
    span = find(source, name)
    draft = _DRAFT.fullmatch(clean[span[0]:span[1]].strip()) if span else None
    if not draft or draft['callee'] not in known:
        return []
    record, callee, first, second = (re.escape(draft[key]) for key in ('record', 'callee', 'first', 'second'))
    if draft['in'] == draft['out'] or first == second or draft['callee'] == name:
        return []
    if re.search(rf'\b(?:{record}|{callee}|{re.escape(name)}|out|in|index|scale|limit)\b', _blank(header)):
        return []
    prelude = clean[:span[0]]
    typedef = list(re.finditer(rf'\btypedef\s+struct\s*{{\s*f32\s+{first}\s*;\s*f32\s+{second}\s*;\s*}}\s*{record}\s*;', prelude))
    prototypes = list(re.finditer(rf'^([ \t]*)f32[ \t]+{callee}\s*\(([^();{{}}]*)\)\s*;', prelude, re.M))
    if len(typedef) != 1 or len(prototypes) != 1 or len(re.findall(rf'\b{record}\b', clean)) != 3:
        return []
    proto = prototypes[0]
    if (len(re.findall(rf'\b{callee}\b', clean)) != 2
            or callee_contracts.signature('f32', proto[2], named=False) != ('f32', ('f32', 'f32'))):
        return []
    replacement = (f'{draft["ret"]} {name}(f64 *out, f64 *in, s32 index, s32 scale, s32 limit) {{\n'
                   f'    *out = {draft["callee"]}(*in, index, scale);\n}}')
    return [(FAMILY, edit(source, [
        (typedef[0].start(), typedef[0].end(), ''),
        (proto.start(), proto.end(), f'{proto[1]}f64 {draft["callee"]}(f64, s32, s32);'),
        (span[0], span[1], replacement),
    ]))]
