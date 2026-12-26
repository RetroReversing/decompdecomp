"""Rewrites that need to know where the project's symbols lie, which neither the C nor the target's listing says.

The repair library reads C and assembly; the addresses are in the project's symbol table. Three N64 functions were stuck on
what only it tells:

- `second_name_same_address`: the target writes one address out twice (`lui`/`addiu` each time) where the C, with one name
  for both uses, gets it once in a register. A graphics task builder's `end - start` size ended where the next section
  begins: the end label and that section's start are two symbols at one address (1545 -> 405). Each use is given the
  other name in turn: the project's own second symbol there, else the address's plain `data_<ADDRESS>`.
  Where the first use left the address in $a0 for a call whose argument the draft lost, the uses up to that call and the
  argument take it together, in one child.
- `cursor_bound_of_previous_buffer`: a cursor compared with its own address, `if (cur >= (u8 *) &cur)`, is what m2c makes of
  the end of the buffer that lies just before the cursor: `&buf[SIZE]` (a loader with ten such tests, 25155 -> 0). IDO
  and GCC keep `&cur` in a register for the loads and write the bound out again.
- `neighbour_globals_as_record`: a scalar whose address the target holds in a register, and the global right after it, are
  members of one record (a count and the pointer after it, 3000 -> 1285).
- `NAMED_RECORDS`: the library's families that write a record back read where its members lie off the names m2c gives them
  (`D_80101234`), so a global somebody has named was no member, nor the base, of any: a menu's table stayed at 710 with
  its first symbol named and reached 10 without. They run here on the source with each such name spelled as its address,
  and the children get the names back.

`read` collects the addresses once per function; `variants` is pure. The Deep Permuter tries the children before its
other passes (deep_permuter.symbol_neighbours_pass), and prove_chain and the profile climb's chain among their families.
The first and last need the target's `%hi`/`%lo` operands, so they are MIPS only (N64, PS1, PS2, PSP): an ARM listing names
its literal pool words, and PROJECT mode keeps its symbols in its own build (ROADMAP.md). The second reads only the C.
"""
from __future__ import annotations

import re

SECOND_NAME = 'second_name_same_address'
BOUND = 'cursor_bound_of_previous_buffer'
RECORD = 'neighbour_globals_as_record'
FAMILIES = (SECOND_NAME, BOUND, RECORD)
SITES = 6  # uses of one address given its second name, one child each
CHILDREN = 12
NAMED_CHILDREN = 16  # of the record families, with the named globals spelled by address
# The library's modules that place a record's members by the addresses in the names of the symbols they stand for.
NAMED_RECORDS = ('typed_record_loops', 'indexed_symbol_records', 'neighbour_globals_record', 'member_address_base_records',
                 'symbol_offset_table_records', 'symbol_offsets_nested_records', 'stepped_offset_record_rows',
                 'stepped_record_loops', 'record_field_array', 'symbol_record_loop', 'table_record_subscripts',
                 'split_record_table_read', 'flat_store_record_array', 'global_byte_run_struct')
BUFFER_MAX = 0x10000  # a "previous" symbol further away than this is no neighbour
RECORD_SPAN = 0x40  # how far after the named global a member read through its address may lie

SIZES = {'u8': 1, 's8': 1, 'char': 1, 'u16': 2, 's16': 2, 'short': 2, 'u32': 4, 's32': 4, 'int': 4, 'f32': 4, 'float': 4}
_LOW = re.compile(r'%lo\(\s*([A-Za-z_]\w*)\s*(?:\+\s*(0x[0-9A-Fa-f]+|\d+)\s*)?\)')
_ADDRESS = re.compile(r'\baddiu\s+\$\w+,\s*\$\w+,\s*' + _LOW.pattern)
_ADDRESS_IN = re.compile(r'\baddiu\s+(\$\w+),\s*\$\w+,\s*' + _LOW.pattern)
# (one way to read each blank: a comment is blanked to a long run of them)
_EXTERN = (r'^[ \t]*extern[ \t]+(?P<type>[A-Za-z_]\w*(?:[ \t]+[A-Za-z_]\w*)*?[ \t]*(?:\*[ \t]*)*)\b(?P<name>{name})\b[ \t]*'
           r'(?P<array>(?:\[[^\]\n]*\])*)[ \t]*;[^\n]*$')


def read(net, proj, fn, source='') -> dict[str, int]:
    """{symbol: address} for the data `fn`'s listing and `source` name, every other name at those addresses, and the
    symbol just before each. {} for a project whose symbols the app doesn't keep."""
    try:
        if not net.is_rom(proj):
            return {}
        table = net.symbols(proj['id'])
        text = (dict(fn).get('asm') or '') + '\n' + (source or '')
        found = {}
        for name in dict.fromkeys(re.findall(r'\b[A-Za-z_]\w*', text)):
            symbol = table.by_name.get(name)
            if symbol is not None and symbol.kind != 'func':
                found[name] = symbol.address
            elif symbol is None and re.match(r'(?:D|data)_', name) and isinstance(address := table.resolve(name), int):
                found[name] = address
        if not found:
            return {}
        wanted = set(found.values())
        for name, symbol in table.by_name.items():
            if symbol.address in wanted and symbol.kind != 'func':
                found.setdefault(name, symbol.address)
        import bisect
        for address in wanted:
            index = bisect.bisect_left(table.starts, address) - 1
            before = table.by_addr.get(table.starts[index]) if index >= 0 else None
            if before is not None and before.kind != 'func' and address - before.address <= BUFFER_MAX:
                found.setdefault(before.name, before.address)
        return found
    except Exception:  # noqa: BLE001 - the addresses only add proposals: a project without them has none
        return {}


def variants(source, name, asm, addresses, header='', arch='mips', rows=()) -> list[tuple[str, str]]:
    """[(family, child)] for the function `name` of `source`; `addresses` from `read`, `rows` the judge's diff of `source`
    when the caller has it."""
    from ..forks.csource import _blank, find
    span = find(source, name) if addresses else None
    if span is None:
        return []
    clean = _blank(source)
    opening = clean.find('{', *span)
    if opening < 0:
        return []
    body = (opening, span[1])
    out = previous_buffer(source, clean, span[0], body, addresses, header)
    if arch == 'mips' and asm:
        out += record(source, clean, span[0], body, asm, addresses, header)
        out += second_name(source, clean, span[0], body, asm, addresses, header, rows)
    found = [(family, child) for family, child in dict.fromkeys(out) if child != source][:CHILDREN]
    return found + [pair for pair in named_records(source, name, clean[slice(*body)], asm, addresses, header, arch)
                    if pair not in found]


def proposals(net, proj, fn, source, asm, header='', rows=()) -> list[tuple[str, str]]:
    """`variants` for a caller that holds the project; never raises (one more lead, not a step anything waits on)."""
    try:
        return variants(source, fn['name'], asm, read(net, proj, fn, source), header, proj['arch'], rows)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger('decompdecomp').info('symbol neighbours failed for %s', fn['name'], exc_info=True)
        return []


def named_records(source, name, body, asm, addresses, header='', arch='mips') -> list[tuple[str, str]]:
    """What `NAMED_RECORDS` make of `source` only once the globals `body` uses under a given name are spelled by their
    address (`gMenuTable` as `D_800E21F0`), those names put back in each child."""
    from . import library_registry
    from .function_names import rename_identifiers
    taken = {word for text in (source, asm, header) for word in re.findall(r'\b(?:D|data)_[0-9A-Fa-f]{8}\b', text or '')}
    spelled = {}
    for word in dict.fromkeys(re.findall(r'(?<![\w.])(?<!->)[A-Za-z_]\w*', body)):
        if word not in addresses or word == name or re.fullmatch(r'D_[0-9A-Fa-f]{8}', word):
            continue
        plain = f'D_{addresses[word]:08X}'
        # (two names at one address are two symbols to the C: neither takes the address's)
        if plain not in taken and plain not in spelled.values():
            spelled[word] = plain
    if not spelled:
        return []
    named = {plain: word for word, plain in spelled.items()}
    listed = {f'func_{plain[2:]}': plain for plain in named}  # the split took a word for code: the listing still does
    texts = [rename_identifiers(text or '', names)
             for text, names in ((source, spelled), (header, spelled), (asm, {**listed, **spelled}))]
    contexts = (library_registry.draft_context(texts[0], name, texts[1], arch, texts[2], ()),
                library_registry.draft_context(source, name, header, arch, asm, ()))
    library = {repair.module for repair in library_registry.library_rules()}
    out = {}
    for repair in library_registry.runnable('draft', arch, unlimited=True):
        if repair.module not in NAMED_RECORDS or not library_registry.wanted(repair):
            continue
        run = library_registry.run_rule if repair.module in library else registry_run
        try:
            children = [(family, rename_identifiers(child, named))
                        for family, child in run(repair.module, **repair.arguments(contexts[0])) or ()]
            if children:  # what the family makes with the names as they are, the draft pass offers
                known = {tuple(pair) for pair in run(repair.module, **repair.arguments(contexts[1])) or ()}
                out.update(dict.fromkeys(pair for pair in children if pair not in known and pair[1] != source))
        except Exception:  # noqa: BLE001 - one family's bug leaves the others' children
            import logging
            logging.getLogger('decompdecomp').info('%s failed on a source with its globals by address', repair.module, exc_info=True)
    return list(out)[:NAMED_CHILDREN]


def registry_run(module, **context):
    """A repair the installed Python package declares (library_registry's own is the Rust library's)."""
    from decomprepair import registry
    return registry.run(module, **context)


def _declaration(name, *texts):
    """The match of `name`'s one plain `extern` line in the first of `texts` that has it, or None."""
    from ..forks.csource import _blank
    for text in texts:
        found = list(re.finditer(_EXTERN.format(name=re.escape(name)), _blank(text or ''), re.M))
        if found:
            return found[0] if len(found) == 1 else None
    return None


def _edited(source, changes):
    for start, end, text in sorted(changes, reverse=True):
        source = source[:start] + text + source[end:]
    return source


def _addressed(asm, addresses, pattern) -> list[int]:
    """The addresses of the symbols (plus offsets) that `pattern`'s operands name in the listing."""
    return [addresses[m[1]] + (int(m[2], 0) if m[2] else 0) for m in pattern.finditer(asm) if m[1] in addresses]


def _line_start(source, at):
    return source.rfind('\n', 0, at) + 1


def previous_buffer(source, clean, start, body, addresses, header):
    """Every comparison of a global with its own address, bounded by the end of the symbol before it: one child."""
    own = re.compile(r'(?P<left>\b(?P<var>[A-Za-z_]\w*)\s*(?:>=|<=|==|!=|>|<)\s*)(?P<bound>(?:\([^()]*\)\s*)?&\s*(?P=var)\b)(?!\s*[\[.(]|->)')
    changes, needed = [], {}
    for m in own.finditer(clean, *body):
        at = addresses.get(m['var'])
        if at is None or re.search(r'(?:\.|->)\s*$', clean[:m.start()]):
            continue
        before = max(((address, other) for other, address in addresses.items() if address < at and other != m['var']),
                     default=None)
        if before is None or at - before[0] > BUFFER_MAX:
            continue
        address, buffer = before
        size = at - address
        declared = _declaration(buffer, source[:start], header)
        if declared is None:
            if re.search(rf'\b{re.escape(buffer)}\b', clean + '\n' + (header or '')):
                continue  # (declared some way this can't read)
            needed[buffer] = f'extern u8 {buffer}[{size}];\n'
            plain = f'&{buffer}[{size}]'
        elif declared['type'].strip() in ('u8', 'unsigned char') and declared['array'].count('[') == 1:
            plain = f'&{buffer}[{size}]'
        else:
            plain = f'((u8 *) {"" if declared["array"] else "&"}{buffer} + {size})'
        cast = re.match(r'\([^()]*\)', m['bound'])
        if cast and re.sub(r'\s', '', cast[0]) != '(u8*)':
            plain = f'{cast[0]} {plain}'
        changes.append((m.start('bound'), m.end('bound'), plain))
    if not changes:
        return []
    line = _line_start(source, start)
    return [(BOUND, _edited(source, [*changes, (line, line, ''.join(needed.values()))]))]


def second_name(source, clean, start, body, asm, addresses, header, rows=()):
    """One child per use of an address the target writes out more than once, that use under the address's other name.
    With `rows`, only an address the target writes out more often than the C does: without them most such addresses are
    already written twice by the C too (none of seven open near-misses of one game gained)."""
    written = _addressed(asm, addresses, _ADDRESS)
    target, ours = (_addressed('\n'.join(row[side] for row in rows if row[0] != ' '), addresses, _ADDRESS) for side in (1, 2))
    out = []
    for name in dict.fromkeys(re.findall(r'\b[A-Za-z_]\w*', clean[slice(*body)])):
        at = addresses.get(name)
        if at is None or written.count(at) < 2:
            continue
        lost = _lost_argument(clean, body, name, asm, source[:start], header)
        if not lost and rows and target.count(at) <= ours.count(at):
            continue
        declared = _declaration(name, source[:start], header)
        if declared is None:
            continue
        # a use of the address itself: an array's name, or `&` of anything else; never a value read from it
        use = (rf'(?<![\w.>&])(?<!->){re.escape(name)}\b(?!\s*[\[.(]|\s*->)' if declared['array'] else
               rf'(?<!&)&\s*{re.escape(name)}\b(?!\s*[\[.(]|\s*->)')
        sites = list(re.finditer(use, clean[:body[1]][body[0]:]))
        if len(sites) < 2:
            continue
        other, extern = _other_name(name, at, declared, source[:start], clean, header, addresses)
        if other is None:
            continue
        line = _line_start(source, start)
        early = [(body[0] + site.start(), body[0] + site.end()) for site in sites if lost and body[0] + site.end() < lost]
        if early and len(early) < len(sites):
            out.append((SECOND_NAME, _edited(source, [(a, b, source[a:b].replace(name, other)) for a, b in early] + [
                (lost, lost, other if declared['array'] else '&' + other), (line, line, extern)])))
        if rows and target.count(at) <= ours.count(at):
            continue
        for site in sites[:SITES]:
            a, b = body[0] + site.start(), body[0] + site.end()
            out.append((SECOND_NAME, _edited(source, [(a, b, source[a:b].replace(name, other)), (line, line, extern)])))
    return out


def _lost_argument(clean, body, name, asm, above, header):
    """Where `f()` lost `name`'s address as its argument (the place between the parentheses), or None: the target forms it
    in $a0, reads a member through it and calls `f` with $a0 as it was, which m2c takes for the read's base alone. The
    argument and the second name only pay together (one screen: 295 with either, 0 with both): one name for this and the
    later uses keeps the address in a saved register."""
    straight = r'(?:(?!.*\bjal\b)(?!\s*\.L)(?!.*\b\w+\s+\$a0,).*\n)*?'
    held = re.search(rf'\baddiu\s+\$a0,\s*\$\w+,\s*%lo\({re.escape(name)}\).*\n{straight}.*\(\$a0\).*\n{straight}'
                     r'.*\bjal\s+(\w+).*\n(?!.*\b\w+\s+\$a0,)', asm)
    if held is None:
        return None
    callee = re.escape(held[1])
    # (declared with no parameter list, as a draft does: a prototype would refuse the argument)
    if re.search(rf'\b{callee}\s*\(\s*\)\s*;', above + '\n' + (header or '')) is None:
        return None
    call = re.compile(rf'(?<![\w.>]){callee}\s*\(\s*(?=\))').search(clean, *body)
    return call.end() if call else None


def _other_name(name, at, declared, above, clean, header, addresses):
    """(another name for `at`, the declaration it needs), typed as `name` is; (None, '') when every one is taken."""
    form = lambda m: (re.sub(r'\s+', '', m['type']), re.sub(r'\s+', '', m['array']))  # noqa: E731
    for other in [*(o for o, address in addresses.items() if address == at and o != name), f'data_{at:08X}']:
        found = _declaration(other, above, header)
        if found is not None and form(found) == form(declared):
            return other, ''
        if other != name and not re.search(rf'\b{other}\b', clean + '\n' + (header or '')):
            return other, f"extern {declared['type'].strip()} {other}{declared['array']};\n"
    return None, ''


def _size(kind):
    kind = re.sub(r'\b(?:const|volatile)\b', '', kind).strip()
    return 4 if kind.endswith('*') else SIZES.get(kind)


def record(source, clean, start, body, asm, addresses, header):
    """A scalar global whose address the target holds in a register, and those it reaches through that register or that
    follow it at once, declared as one record. GCC reads a lone scalar where it lies (`%lo(sym)($rX)`): the address in a
    register is what a record's member gets, whether the next member goes through it or not."""
    reached = _reached(asm, addresses)
    declared = {}
    for m in re.finditer(_EXTERN.format(name=r'[A-Za-z_]\w*'), clean[:start], re.M):
        if m['name'] in addresses and not m['array'] and _size(m['type']) \
                and re.search(rf'\b{re.escape(m["name"])}\b', clean[slice(*body)]):
            declared[m['name']] = m
    by_address = {addresses[name]: name for name in declared}
    out = []
    for at in sorted(reached.keys() & by_address.keys()):
        members, end = [at], at + _size(declared[by_address[at]]['type'])
        for other in sorted(address for address in by_address if address > at):
            width = _size(declared[by_address[other]]['type'])
            if other - at in reached[at] or other == -(-end // width) * width:
                members.append(other)
                end = other + width
        if len(members) < 2:
            continue
        first = by_address[at]
        tag = f'{first}_record'
        if re.search(rf'\b(?:{"|".join(map(re.escape, (tag, *(by_address[m] for m in members))))})\b', header or '') \
                or tag in clean:
            continue
        fields, end = [], 0
        for member in members:
            kind, offset = declared[by_address[member]]['type'].strip(), member - at
            align = _size(kind)
            if offset < end or offset % align:
                break
            if offset != -(-end // align) * align:
                fields.append(f'u8 pad{end:X}[{offset - end}];')
            fields.append(f'{kind}{"" if kind.endswith("*") else " "}unk{offset:X};')
            end = offset + align
        else:
            child = _as_record(source, clean, [(by_address[m], declared[by_address[m]], m - at) for m in members], first, tag, fields)
            if child:
                out.append((RECORD, child))
    return out


def _reached(asm, addresses) -> dict[int, set]:
    """{address the target writes into a register: the other offsets it reads or writes through that register}."""
    found = {}
    for m in _ADDRESS_IN.finditer(asm):
        if m[2] in addresses:
            at = addresses[m[2]] + (int(m[3], 0) if m[3] else 0)
            again = re.search(rf'\b(?:lui|addiu)\s+{re.escape(m[1])},[^\n]*%', asm[m.end():])
            within = asm[m.end():m.end() + again.start()] if again else asm[m.end():]
            offsets = {int(o, 0) for o in re.findall(rf'\b[ls]\w+\s+\$\w+,\s*(0x[0-9A-Fa-f]+|\d+)\({re.escape(m[1])}\)', within)}
            found.setdefault(at, set()).update(o for o in offsets if 0 < o < RECORD_SPAN)
    return found


def _as_record(source, clean, members, first, tag, fields):
    changes, offsets = [], {}
    for name, line, offset in members:
        end = line.end() + (line.end() < len(source))
        changes.append((line.start(), end, f'typedef struct {{ {" ".join(fields)} }} {tag};\nextern {tag} {first};\n' if name == first else ''))
        offsets[name] = offset
    words = '|'.join(map(re.escape, offsets))
    # an in-struct read already spelled for the scalar (`((struct { T v; } *) &G)->v`) is the member itself
    wrapped = re.compile(rf'\(\(struct\s*\{{[^{{}}]*\bv;\s*\}}\s*\*\s*\)\s*&\s*({words})\s*\)\s*->\s*v\b')
    done = []
    for m in wrapped.finditer(clean):
        done.append(m.span())
        changes.append((*m.span(), f'{first}.unk{offsets[m[1]]:X}'))
    for m in re.finditer(rf'(?<![\w.])(?<!->)\b({words})\b', clean):
        inside = any(a <= m.start() < b for a, b in done) or any(line.start() <= m.start() < line.end() for _, line, _ in members)
        if inside:
            continue
        changes.append((*m.span(), f'{first}.unk{offsets[m[1]]:X}'))
    return _edited(source, changes)
