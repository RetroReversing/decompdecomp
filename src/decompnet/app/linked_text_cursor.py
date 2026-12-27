"""Recover a fixed-stride text cursor and its matched queue call contract."""

import hashlib
import re

from decomprepair.integer_repair_support import IDENT

from ..arch.mips_profile_evidence import words_of
from ..forks.csource import _blank, find
from ..repairs._registry import RunError
from . import library_registry, linked_banked_text
from .callback_symbol_evidence import _link_pair, _word
from .linked_packed_selector import _special
from .linked_two_double_outputs import _calls
from .sdk_nested_formatter import _relocations

FAMILY = 'linked_text_cursor'
_TYPE = 'RepairTextCursorOwner'
_COLOR = 'overridden_default_into_else_arm'
_FACT = re.compile(r'^/\* decompdecomp text cursor: ([0-9a-f]{64}) \*/$', re.M)
_DECL = re.compile(rf's32 (?P<callee>{IDENT})\(s32, s32, s32, s32, s32\);\s*extern void \*(?P<owner>{IDENT});')


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name):
    span = find(source, name)
    clean = _blank(source)
    if not span or clean[span[1]:].strip():
        return None
    decl = _DECL.fullmatch(clean[:span[0]].strip())
    if not decl:
        return None
    owner, callee = map(re.escape, decl.groups()[::-1])
    blink = rf'\*\(s32 \*\)\(\(s8 \*\){owner} \+ 0x1C\)'
    shape = (
        rf'void {re.escape(name)}\(s16 (?P<row>{IDENT})\)\s*\{{\s*'
        rf's32 (?P<y>{IDENT});\s*s32 (?P<offset>{IDENT});\s*s32 (?P<text>{IDENT});\s*s32 (?P<color>{IDENT});\s*'
        rf's16 (?P<selected>{IDENT});\s*(?P=selected) = (?P=row);\s*'
        rf'(?P=text) = \*\(s32 \*\)\(\(s8 \*\){owner} \+ 0x14C\);\s*'
        r'(?P=y) = 0x28;\s*(?P=offset) = 0;\s*do \{\s*if \(\(\s*(?P=selected) \* 0x10\) == (?P=offset)\) \{\s*'
        rf'{blink} = {blink} \+ 1;\s*(?P=color) = 0;\s*'
        rf'if \(\({blink} & 0x10\) \|\| 0 == 1\) \{{\s*(?P=color) = 6;\s*\}}\s*'
        rf'{callee}\((?P=text), 0x18, (?P=y), 0, (?P=color)\);\s*\}}\s*else \{{\s*'
        rf'{callee}\((?P=text), 0x18, (?P=y), 0, 0\);\s*\}}\s*'
        r'(?P=offset) \+= 0x10;\s*(?P=text) \+= 0x10;\s*(?P=y) \+= 8;\s*'
        r'\} while \((?P=offset) != 0x30\);\s*\}'
    )
    hit = re.fullmatch(shape, clean[slice(*span)].strip())
    if not hit or len({name, *decl.groups(), *hit.groups()}) != 9:
        return None
    return decl.groupdict() | hit.groupdict()


def _linked_owner(fn, callee):
    if _calls(fn, callee) != [37, 44]:
        return None
    words = words_of(fn['target'] or b'', True)
    if len(words) != 60:
        return None
    slot = _link_pair(words, _relocations(fn), 2, 3)
    if not slot:
        return None
    # The selected row is compared as a byte offset. Both calls receive
    # the current string pointer and advance the cursor by one 16-byte row.
    required = {
        4: _word(0x23, slot[0], 15, 0),
        6: _special(0, right=4, dest=21, shift=16),
        14: _special(3, right=21, dest=14, shift=16),
        15: _word(0x23, 15, 18, 0x14C),
        16: _word(9, 0, 16, 0x28),
        17: _special(0, right=14, dest=22, shift=4),
        18: _special(0x25, dest=17),
        19: _word(9, 0, 20, 0x30),
        20: _word(5, 22, 17, 20),
        21: _special(0x25, left=18, dest=4),
        22: _word(0x23, slot[0], 2, 0),
        23: _special(0x25, left=18, dest=4),
        24: _word(0x23, 2, 24, 0x1C),
        25: _word(9, 0, 5, 0x18),
        26: _word(9, 24, 25, 1),
        27: _word(0x2B, 2, 25, 0x1C),
        28: _word(0x23, slot[0], 8, 0),
        29: _special(0x25, dest=2),
        30: _word(0x23, 8, 9, 0x1C),
        31: _special(0x25, left=16, dest=6),
        32: _word(0xC, 9, 10, 0x10),
        33: _word(4, 10, 0, 3),
        34: _special(0x25, dest=7),
        35: _word(4, 0, 0, 1),
        36: _word(9, 0, 2, 6),
        38: _word(0x2B, 29, 2, 0x10),
        39: _word(4, 0, 0, 7),
        40: _word(9, 17, 17, 16),
        41: _word(9, 0, 5, 0x18),
        42: _special(0x25, left=16, dest=6),
        43: _special(0x25, dest=7),
        45: _word(0x2B, 29, 0, 0x10),
        46: _word(9, 17, 17, 16),
        47: _word(9, 18, 18, 16),
        48: _word(5, 17, 20, -29),
        49: _word(9, 16, 16, 8),
    }
    return slot[1] if all(words[index] == expected for index, expected in required.items()) else None


def evidence(net, store, proj, console, fn, source):
    if not console.big_endian or not hasattr(net, 'symbols') or not (site := _site(source, fn['name'])):
        return []
    rows = store.all(
        "SELECT name,vram,target,relocs,matched_source FROM functions WHERE project_id=? AND status='matched' "
        'AND gone_mark IS NULL AND name=? LIMIT 2',
        proj['id'], site['callee'],
    )
    if len(rows) != 1:
        return []
    row = rows[0]
    dest = _linked_owner(fn, row['vram'])
    if not dest or net.symbols(proj['id']).resolve(site['owner']) != dest or not linked_banked_text._linked(row):
        return []
    typed = re.compile(
        rf'\bvoid {re.escape(row["name"])}\(const char \*(?P<text>{IDENT}), s32 {IDENT}, s32 {IDENT}, '
        rf'u16 {IDENT}, s16 {IDENT}\)\s*\{{'
    ).search(_blank(row['matched_source'] or ''))
    if not typed:
        return []
    return [f'/* decompdecomp text cursor: {hashlib.sha256(source.encode()).hexdigest()} */']


def variants(source, name, header, callees, asm):
    if hashlib.sha256(source.encode()).hexdigest() not in _FACT.findall(callees) or not (site := _site(source, name)):
        return []
    if {site['owner'], site['callee'], _TYPE}.intersection(re.findall(IDENT, _blank(header))):
        return []
    staged = """typedef struct {{
    u8 pad00[0x1C];
    u32 blink;
    u8 pad20[0x12C];
    const char *rows;
}} {record};

extern {record} *{owner};
void {callee}(const char *, s32, s32, u16, s16);

void {name}(s16 {row}) {{
    s32 {y} = 0x28;
    s16 {selected} = {row};
    s32 {offset} = 0;
    const char *{text} = {owner}->rows;
    do {{
        if ({selected} * 16 == {offset}) {{
            s32 {color};
            {owner}->blink += 1;
            {color} = 0;
            if ({owner}->blink & 0x10) {{
                {color} = 6;
            }}
            {callee}({text}, 0x18, {y}, 0, {color});
            {offset} += 0x10;
        }} else {{
            {callee}({text}, 0x18, {y}, 0, 0);
            {offset} += 0x10;
        }}
        {text} += 16;
        {y} += 8;
    }} while ({offset} != 0x30);
}}
""".format(name=name, record=_TYPE, **site)
    try:
        colors = library_registry.run_rule(f'rule:{_COLOR}', source=staged, name=name, asm=asm, header=header, arch='mips')
    except RunError:
        colors = []
    if len(colors) == 1:
        return [(FAMILY, colors[0][1])]
    return [(FAMILY, staged)]
