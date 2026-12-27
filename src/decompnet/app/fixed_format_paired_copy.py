"""Compose the paired-copy rule with a verified fixed-format state initializer."""
import hashlib
import re

from decomprepair.integer_repair_support import IDENT
from decomprepair.mips_return_paths import caller_use

from ..arch.mips import JAL, jump_target
from ..arch.mips_profile_evidence import words_of
from ..arch.mips_runtime import incoming_arguments
from ..forks.csource import _blank, find
from ..repairs._registry import RunError
from ..rom.match import R_MIPS_26
from . import library_registry, return_contract_evidence
from .callback_symbol_evidence import _link_pair
from .sdk_nested_formatter import _relocations, _typed_callback_store
from .sdk_nested_forward import _verified_sdk

FAMILY = 'linked_fixed_format_paired_copy'
_PAIRED = 'm2c_paired_fpu_word_copy_as_double'
_FACT = re.compile(rf'^/\* decompdecomp fixed-format paired copy: ([0-9a-f]{{64}}) ({IDENT}) \*/$', re.M)
_PREFIX = re.compile(
    rf'\{{\s*(?P<child>{IDENT}) = M2C_FIELD\((?P<owner>{IDENT}), M2C_UNK \*\*, 0xC\);\s*'
    rf'sprintf\((?P=owner) \+ 0x26, "(?P<literal>[A-Za-z0-9]{{1,25}})", &(?P=child)\);\s*',
)
_END = (
    r'\*\(float \*\) \(\(char \*\) \(\*\(int \*\) \(\(char \*\) &{owner} \+ 0x0\)\) \+ {offset}\) = 0\.0f;\s*'
)
_TAIL = (
    r'M2C_FIELD\({owner}, s8 \*, 0x80\) = 0x20;\s*'
    r'M2C_FIELD\({owner}, s32 \*, 0x108\) = 0;\s*'
    r'M2C_FIELD\({owner}, f32 \*, 0x58\) = 1\.0f;\s*'
    r'M2C_FIELD\({owner}, s16 \*, 0x74\) = \(s16\) M2C_FIELD\({child}, s16 \*, 0x74\);\s*'
    r'M2C_FIELD\({owner}, u16 \*, 0x22\) = \(u16\) M2C_FIELD\({child}, u16 \*, 0x22\);\s*'
    r'M2C_FIELD\({owner}, s16 \*, 0x76\) = 9;\s*'
    r'M2C_FIELD\({owner}, u8 \*, 0x118\) = \(u8\) \(M2C_FIELD\({owner}, u8 \*, 0x118\) \| 0x80\);\s*'
    r'M2C_FIELD\({owner}, M2C_UNK \*\*, 0\) = &(?P<callback>{ident});\s*\}}\s*'
)


def without_facts(text):
    return _FACT.sub('', text)


def _site(source, name, paired=False):
    span = find(source, name)
    if not span:
        return None
    signature = re.match(rf'void\s+{re.escape(name)}\s*\(\s*void\s*\)\s*', source[slice(*span)])
    if not signature:
        return None
    body = source[span[0] + signature.end():span[1]]
    prefix = _PREFIX.match(body)
    if not prefix or prefix['owner'] == prefix['child']:
        return None
    owner, child = (re.escape(prefix[key]) for key in ('owner', 'child'))
    copies = ((0x44, 0x40), (0x4c, 0x48), (0x50, 0x50))
    if paired:
        copy = ''.join(
            rf'M2C_FIELD\({owner}, f64 \*, 0x{src:X}\) = (?:\(f64\) )?'
            rf'M2C_FIELD\({child}, f64 \*, 0x{src:X}\);\s*' for _, src in copies
        )
    else:
        copy = ''.join(
            rf'M2C_FIELD\({owner}, f32 \*, 0x{dst:X}\) = \(f32\) '
            rf'M2C_FIELD\({child}, f32 \*, 0x{src:X}\);\s*' for dst, src in copies
        )
    zero = ''.join(_END.format(owner=owner, offset=value) for value in ('0x5c', '0x64', '0x60'))
    tail = _TAIL.format(owner=owner, child=child, ident=IDENT)
    end = re.fullmatch(copy + zero + tail, body[prefix.end():])
    if not end or source[span[1]:].strip():
        return None
    callback = end['callback']
    declarations = re.search(
        rf'(?m)^M2C_UNK sprintf\(void \*, M2C_UNK \*, void \*\*\);\s*'
        rf'extern u8 \*{owner};\s*extern void \*{child};\s*'
        rf'extern M2C_UNK {re.escape(callback)};\s*\Z',
        _blank(source[:span[0]]),
    )
    if not declarations or 'PairedCopyState' in source[:declarations.start()]:
        return None
    return prefix, callback, declarations.start()


def _linked(fn):
    raw = dict(fn).get('target')
    if not raw or len(raw) != 80 * 4:
        return None
    words = words_of(raw, True)
    relocs = _relocations(fn)
    owner = _link_pair(words, relocs, 0, 1)
    child = _link_pair(words, relocs, 6, 7)
    literal = _link_pair(words, relocs, 8, 9)
    callback_high, callback_low = 57, 62
    callback = _link_pair(words, relocs, callback_high, callback_low)
    if not all((owner, child, literal, callback)) or (owner[0], child[0], literal[0], callback[0]) != (2, 6, 5, 8):
        return None
    if _link_pair(words, relocs, 13, 14) != child or _link_pair(words, relocs, 16, 17) != owner:
        return None
    if words[11] >> 26 != JAL:
        return None
    formatter = jump_target(words[11], fn['vram'] + 44)
    if relocs.get((44, R_MIPS_26)) != formatter:
        return None
    # a2 holds the child-global slot for the delay-slot publication. The
    # only formatter arguments for a verified literal are a0 and a1.
    if list(words[2:6]) != [0x8C430000, 0x27BDFFE8, 0xAFBF0014, 0x8C6E000C] or words[10] != 0x24640026 or words[12] != 0xACCE0000:
        return None
    state_reads = [words[15], *words[18:]]
    state_callback = (1 + callback_high - 18, 1 + callback_low - 18)
    if not _writes_state(state_reads, state_callback):
        return None
    addresses = owner[1], child[1], literal[1], callback[1], formatter
    return addresses if len(set(addresses)) == 5 else None


def _writes_state(words, callback_halves):
    """Recognize the field writes through the two linked global pointers."""
    if len(words) < 4 or list(words[-4:]) != [0x8FBF0014, 0x27BD0018, 0x03E00008, 0]:
        return False
    gpr = {0: 0, 2: 'owner slot', 6: 'child slot'}
    fpr = {}
    writes = []
    loads = {0x23: 'word', 0x21: 'half', 0x25: 'unsigned half', 0x24: 'unsigned byte', 0x31: 'float'}
    stores = {0x2B: 'word', 0x29: 'half', 0x28: 'byte', 0x39: 'float'}
    high, low = callback_halves
    for index, word in enumerate(words[:-4]):
        op, base, reg, arg = word >> 26, (word >> 21) & 31, (word >> 16) & 31, word & 0xFFFF
        if index == high:
            gpr[8] = None  # This relocated address is incomplete until its low half.
        elif index == low:
            if gpr.get(8) is not None:
                return False
            gpr[8] = 'callback'
        elif word == 0:
            continue
        elif op in loads:
            origin = gpr.get(base)
            if op == 0x23 and arg == 0 and origin in ('owner slot', 'child slot'):
                gpr[reg] = origin.split()[0]
            elif (origin == 'child' and (op, arg) in {
                    (0x31, 0x40), (0x31, 0x44), (0x31, 0x48), (0x31, 0x4C),
                    (0x31, 0x50), (0x31, 0x54), (0x21, 0x74), (0x25, 0x22),
                }) or (origin == 'owner' and (op, arg) == (0x24, 0x118)):
                (fpr if op == 0x31 else gpr)[reg] = (origin, loads[op], arg)
            else:
                return False
        elif op in stores and gpr.get(base) == 'owner':
            writes.append((stores[op], arg, (fpr if op == 0x39 else gpr).get(reg)))
        elif op == 0x09 and base == 0:
            gpr[reg] = arg
        elif op == 0x0F and base == 0:
            gpr[reg] = arg << 16
        elif op == 0x0D and base in gpr:
            gpr[reg] = ('or', gpr[base], arg)
        elif op == 0x11 and base == 4 and arg & 0x7FF == 0:
            fpr[arg >> 11] = gpr.get(reg)
        else:
            return False
        if gpr.get(0) != 0:
            return False
    pairs = [('float', offset, ('child', 'float', offset)) for offset in range(0x40, 0x58, 4)]
    return writes == pairs + [
        ('float', 0x5C, 0), ('float', 0x64, 0), ('float', 0x60, 0),
        ('byte', 0x80, 0x20), ('word', 0x108, 0), ('float', 0x58, 0x3F800000),
        ('half', 0x74, ('child', 'half', 0x74)), ('half', 0x22, ('child', 'unsigned half', 0x22)),
        ('half', 0x76, 9), ('byte', 0x118, ('or', ('owner', 'unsigned byte', 0x118), 0x80)),
        ('word', 0, 'callback'),
    ]


def _verified_callback(net, store, proj, row, owner, owner_address, parent):
    name = row['name']
    source = row['matched_source'] if row['status'] == 'matched' else row['best_source']
    span = find(source, name) if source else None
    if not span or not re.match(rf'\s*void\s+{re.escape(name)}\s*\(\s*void\s*\)\s*\{{', _blank(source[slice(*span)])):
        return False
    if row['status'] == 'matched':
        return True
    if not hasattr(net, 'xrefs') or row['status'] != 'open' or not row['asm'] or not row['target'] or len(row['target']) > 512:
        return False
    asm = net._asm_text(row, proj)
    live = incoming_arguments(asm)
    if not live or any(live.get(key) for key in ('integer', 'floating', 'incoming_stack_slots')):
        return False
    if any(use['use'] == 'consumed' for _, caller in return_contract_evidence._callers(net, proj, row)
           for use in caller_use(caller, name)):
        return False
    siblings = store.all(
        "SELECT matched_source,relocs FROM functions WHERE project_id=? AND status='matched' "
        'AND name != ? AND gone_mark IS NULL AND relocs LIKE ? ORDER BY abs(vram - ?) LIMIT 96',
        proj['id'], parent, f'%{owner_address}]%', row['vram'],
    )
    return any(owner_address in _relocations(sibling).values()
               and _typed_callback_store(_blank(sibling['matched_source'] or ''), owner) for sibling in siblings)


def evidence(net, store, proj, cfg, console, fn, source):
    from ..network import NetworkError

    if not console.big_endian or not all(hasattr(net, key) for key in ('reader', 'symbols', '_asm_text')):
        return []
    site = _site(source, fn['name'])
    linked = _linked(fn) if site else None
    if not linked:
        return []
    prefix, callback, _ = site
    owner, child, literal, callback_address, formatter = linked
    symbols = net.symbols(proj['id'])
    if any(symbols.resolve(prefix[key]) != address for key, address in (('owner', owner), ('child', child))):
        return []
    symbol, offset = symbols.name_at(literal)
    if offset or not re.fullmatch(IDENT, symbol) or symbols.resolve(symbol) != literal:
        return []
    literal_bytes = prefix['literal'].encode('ascii') + b'\0'
    try:
        if net.reader(proj, fn)(literal, len(literal_bytes)) != literal_bytes:
            return []
    except (NetworkError, OSError, ValueError, KeyError):
        return []
    rows = store.all(
        'SELECT id,name,vram,status,size,target,relocs,meta,matched_source,best_source,asm,rom_offset,unit '
        'FROM functions WHERE project_id=? AND gone_mark IS NULL AND vram IN (?,?) LIMIT 3',
        proj['id'], callback_address, formatter,
    )
    by_address = {row['vram']: row for row in rows}
    if len(rows) != 2 or set(by_address) != {callback_address, formatter}:
        return []
    sdk, target = by_address[formatter], by_address[callback_address]
    if (sdk['name'] != 'sprintf' or not _verified_sdk(proj, cfg, sdk, 'sprintf') or target['name'] != callback
            or not _verified_callback(net, store, proj, target, prefix['owner'], owner, fn['name'])):
        return []
    return [f'/* decompdecomp fixed-format paired copy: {hashlib.sha256(source.encode()).hexdigest()} {symbol} */']


def variants(source, name, header='', callees='', asm=''):
    digest = hashlib.sha256(source.encode()).hexdigest()
    symbols = {symbol for anchor, symbol in _FACT.findall(callees) if digest == anchor}
    if len(symbols) != 1 or not asm:
        return []
    try:
        copies = library_registry.run_rule(f'rule:{_PAIRED}', source=source, name=name, asm=asm, header=header, arch='mips')
    except RunError:
        return []
    if len(copies) != 1 or copies[0][0] != _PAIRED or not (site := _site(copies[0][1], name, paired=True)):
        return []
    prefix, callback, declarations = site
    owner, child = prefix['owner'], prefix['child']
    symbol = symbols.pop()
    if len({owner, child, symbol, callback, name}) != 5:
        return []
    result = f"""\
typedef struct PairedCopyState {{
    void (*next)(void);
    u8 pad04[8];
    struct PairedCopyState *child;
    u8 pad10[0x12];
    u16 index;
    u8 pad24[2];
    char label[0x1A];
    f64 x, y, z;
    f32 scale, velocityX, velocityY, velocityZ;
    u8 pad68[0xC];
    s16 shade, texture;
    u8 pad78[8];
    u8 type;
    u8 pad81[0x87];
    s32 timer;
    u8 pad10C[0xC];
    u8 flags;
}} PairedCopyState;

extern PairedCopyState *{owner};
extern PairedCopyState *{child};
extern const char {symbol}[];
int sprintf(char *, const char *, ...);
void {callback}(void);

void {name}(void) {{
    {child} = {owner}->child;
    sprintf({owner}->label, {symbol});
    {owner}->x = {child}->x;
    {owner}->y = {child}->y;
    {owner}->z = {child}->z;
    {owner}->velocityX = 0.0f;
    {owner}->velocityZ = 0.0f;
    {owner}->velocityY = 0.0f;
    {owner}->type = 0x20;
    {owner}->timer = 0;
    {owner}->scale = 1.0f;
    {owner}->shade = {child}->shade;
    {owner}->index = {child}->index;
    {owner}->texture = 9;
    {owner}->flags |= 0x80;
    {owner}->next = {callback};
}}
"""
    return [(FAMILY, copies[0][1][:declarations] + result)]
