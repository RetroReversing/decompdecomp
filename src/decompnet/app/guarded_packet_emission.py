"""Restore a missing guard using the linked flag and packet writes in both branch paths."""
import hashlib
import re

from decomprepair import symbol_base_repairs
from decomprepair.integer_repair_support import IDENT, edit, view

from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import JR_RA, words_of
from ..forks.csource import _blank
from ..rom.match import R_MIPS_HI16, R_MIPS_LO16
from .sdk_nested_formatter import _relocations

FAMILY = 'guarded_packet_emission'
_FACT = re.compile(r'^/\* decompdecomp guarded packet emission: ([0-9a-f]{64}) \*/$', re.M)
_NUMBER = r'(?:0[xX][0-9a-fA-F]+|[1-9]\d*|0)'
_PACKET = re.compile(
    rf'(?P<block>\{{)\s*(?P<type>{IDENT})\s*\*\s*(?P<local>{IDENT})\s*=\s*(?P<cursor>{IDENT})\+\+\s*;\s*'
    rf'(?P=local)->words\.w1\s*=\s*\(unsigned\s+int\)\s*\(\s*&(?P<packet>{IDENT})\s*\)\s*;\s*'
    rf'(?P=local)->words\.w0\s*=\s*(?P<command>{_NUMBER})\s*;\s*(?P<flag>{IDENT})\s*=\s*0\s*;\s*\}}',
)


def without_facts(text):
    return _FACT.sub('', text)


def _source_site(source, name, header=''):
    part = view(source, name)
    if not part:
        return None
    body = part.clean[part.opening:part.end]
    if re.search(r'\b(?:volatile|asm|__asm__)\b|^\s*#', body, re.M):
        return None
    hits = list(_PACKET.finditer(body))
    if len(hits) != 1:
        return None
    site = hits[0]
    suffix = re.fullmatch(
        rf'\s*(?P<emit>{IDENT})\s*\(\s*{re.escape(site["cursor"])}\+\+\s*,\s*(?P<command>{_NUMBER})\s*,'
        rf'\s*&(?P<packet>{IDENT})\s*\)\s*;\s*\}}\s*',
        body[site.end():],
    )
    if not suffix or int(suffix['command'], 0) != int(site['command'], 0):
        return None
    context = _blank(source[:part.opening] + '\n' + header)
    packet_type = re.escape(site['type'])
    cursor = re.escape(site['cursor'])
    flag = re.escape(site['flag'])
    emit = re.escape(suffix['emit'])
    prefix = re.fullmatch(
        rf'\{{\s*(?P<locals>(?:u8\s*\*\s*{IDENT}\s*;\s*)*)'
        rf'(?:{emit}\s*\(\s*{cursor}\+\+\s*,\s*{_NUMBER}\s*,\s*(?:0|&{IDENT})\s*\)\s*;\s*)*',
        body[:site.start()],
    )
    if not prefix or set(re.findall(IDENT, prefix['locals'])) & {site['flag'], site['cursor'], site['type']}:
        return None
    if not re.search(r'\btypedef\s+union\s*\{\s*struct\s*\{\s*unsigned\s+int\s+w0\s*;\s*'
                     rf'unsigned\s+int\s+w1\s*;\s*\}}\s*words\s*;\s*long\s+long\s+{IDENT}\s*;\s*\}}\s*{packet_type}\s*;', context):
        return None
    if not re.search(rf'\bextern\s+{packet_type}\s*\*\s*{cursor}\s*;', context):
        return None
    if not re.search(rf'\bextern\s+(?:int|s32|u32|unsigned\s+int)\s+{flag}\s*;', context):
        return None
    protected = '|'.join(re.escape(name) for name in (site['flag'], site['cursor'], site['type'], site['packet'], suffix['packet']))
    if re.search(rf'^\s*#\s*define\s+(?:{protected})\b', context, re.M):
        return None
    if re.search(rf'\b(?:volatile|const)\b[^;\n]*\b(?:{flag}|{cursor}|{packet_type})\b', context):
        return None
    return part.opening + site.start('block'), [site[key] for key in ('flag', 'cursor', 'packet')] + [suffix['packet']], int(site['command'], 0)


def _addr(base, offset):
    return (base[1] + offset) & 0xffffffff if base[0] == 'int' else None


def _packet_stores(cursor, packet, command):
    base = ('int', cursor)
    pointer = ('load', (4, True, False), base, 0)
    word = (4, False)
    return {
        (word, base, 0, ('op', '+', pointer, ('int', 8))),
        (word, pointer, 0, ('int', command)),
        (word, pointer, 4, ('int', packet)),
    }


def _linked(fn, big_endian, addresses, command):
    flag, cursor, packet, next_packet = addresses
    raw = dict(fn).get('target')
    if not raw or len(raw) % 4 or not 24 <= len(raw) // 4 <= 64:
        return False
    words = words_of(raw, big_endian)
    if any(word and word != JR_RA and word >> 26 not in (4, 9, 13, 15, 35, 43) for word in words):
        return False
    relocs = _relocations(fn)
    relocated = {(kind, value) for (_, kind), value in relocs.items()}
    if any((kind, address) not in relocated
           for address in addresses for kind in (R_MIPS_HI16, R_MIPS_LO16)):
        return False
    flow = Flow(words, {}, fn['vram'])
    if len(flow.tests) != 1 or words.count(JR_RA) != 1 or list(flow.returns) != [len(words) - 2]:
        return False
    branch, (cond, join) = next(iter(flow.tests.items()))
    if words[branch] >> 26 != 4 or sum(word >> 26 == 4 for word in words) != 1:
        return False
    if not branch + 2 < join < len(words) - 2:
        return False
    if cond[:2] != ('op', '==') or cond[3] != ('int', 0):
        return False
    test = cond[2]
    if test[:2] != ('load', (4, True, False)) or _addr(*test[2:]) != flag:
        return False
    if set(flow.paths.get(join, ())) != {branch, join - 1}:
        return False
    guarded = [item for at, item in flow.stores.items() if branch + 2 <= at < join]
    after = [item for at, item in flow.stores.items() if at >= join]
    if len(guarded) != 4 or len(after) != 3 or branch + 1 in flow.stores:
        return False
    clear = [item for item in guarded if item[0] == (4, False) and item[3] == ('int', 0)
             and _addr(item[1], item[2]) == flag]
    return (len(clear) == 1 and set(guarded) - set(clear) == _packet_stores(cursor, packet, command)
            and set(after) == _packet_stores(cursor, next_packet, command))


def evidence(net, proj, console, fn, source):
    site = _source_site(source, fn['name'])
    if not site:
        return []
    _, names, command = site
    symbols = net.symbols(proj['id'])
    addresses = [symbols.resolve(name) for name in names]
    if any(address is None for address in addresses) or len(set(addresses)) != 4:
        return []
    if not _linked(fn, console.big_endian, addresses, command):
        return []
    return [f'/* decompdecomp guarded packet emission: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header='', callees='', asm=''):
    if not asm or hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees):
        return []
    site = _source_site(source, name, header)
    if not site:
        return []
    at, names, _ = site
    flag = names[0]
    guarded = edit(source, [(at, at, f'if ({flag} != 0) ')])
    # A score-gated search may reject the guard by itself. Reuse the library's
    # local address binding anchored at the flag test so both edits are measured.
    anchored = re.compile(
        rf'(?P<local>{IDENT})\s*=\s*&{re.escape(flag)}\s*;\s*'
        rf'if\s*\(\s*\(\*(?P=local)\)\s*!=\s*0\s*\)\s*\{{',
    )
    for family, child in symbol_base_repairs.variants(guarded, name, asm):
        if family == 'symbol_address_local' and anchored.search(_blank(child)):
            return [(FAMILY, child)]
    return []
