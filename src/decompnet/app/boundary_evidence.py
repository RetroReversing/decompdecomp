"""Original-image evidence for human and agent review, independent of candidate similarity."""
import json

from .. import arch
from ..network import NetworkError
from . import boundary_repairs as repairs
from . import extent_entries

EDGE_WORD_LIMIT = 65536
EDGE_LIMIT = 80
WINDOW_WORDS = 8


def _project_inputs(proj):
    # Reporting token usage is not a change to original instructions or their mapping.
    values = dict(proj)
    cfg = json.loads(values['config']); cfg.pop('spend', None)
    values['config'] = cfg
    return values


def revision(net, proj, name):
    """Original layout and relevant entry states stay stable while unrelated agents improve C."""
    rows = [dict(r) for r in net.project_store(proj['id']).all('SELECT id,name,vram,rom_offset,size,target,unit,status,meta '
            'FROM functions WHERE project_id=? ORDER BY id', proj['id'])]
    selected = next((r for r in rows if r['name'] == name), None)
    for row in rows:
        meta = json.loads(row.pop('meta') or '{}')
        row['gone'] = bool(meta.get('gone')); row['boundary_override'] = bool(meta.get('boundary_override'))
        neighbour = selected and row['unit'] == selected['unit'] and row['vram'] is not None and selected['vram'] is not None and (
            row['vram'] + row['size'] == selected['vram'] or row['vram'] == selected['vram'] + selected['size'])
        if row['name'] != name and not neighbour: row.pop('status')
    symbols = [dict(r) for r in net.project_store(proj['id']).all('SELECT * FROM symbols WHERE project_id=? ORDER BY name', proj['id'])]
    return repairs._digest([_project_inputs(net.project_row(proj['slug'])), rows, symbols])


def assembly(reader, image, owner, start, end, points, big_endian):
    """Keep both sides of every disputed boundary visible even for a large function."""
    offsets = set()
    for point in points:
        offset = owner.rom_start + point - owner.vram
        offsets.update(range(max(owner.rom_start, offset - WINDOW_WORDS * 4),
                             min(owner.rom_end, len(image)-3, offset + WINDOW_WORDS * 4), 4))
    lines = []
    for offset in sorted(offsets):
        address = owner.vram + offset - owner.rom_start
        line = reader(int.from_bytes(image[offset:offset+4], 'big' if big_endian else 'little'), address)
        prior = reader(int.from_bytes(image[offset-4:offset], 'big' if big_endian else 'little'), address-4) if offset-4 >= owner.rom_start else None
        lines.append({**line, 'inside': start <= address < end,
                      'delay_slot_of': address-4 if prior and prior['delay_slot'] else None})
    return lines


def _instructions(row, reader, image, owner, big_endian):
    """(image offset, the reader's facts) for every word of a function."""
    for at in range(row['rom_offset'], row['rom_offset'] + row['size'] - 3, 4):
        yield at, reader(int.from_bytes(image[at:at+4], 'big' if big_endian else 'little'), owner.vram + at - owner.rom_start)


def _windows(lines, points, start, end):
    """The lines around each disputed address, WINDOW_WORDS on each side, from `lines` in address order."""
    kept = set()
    for point in points:
        at = next((i for i, line in enumerate(lines) if line['address'] + line['size'] > point), len(lines))
        kept.update(range(max(0, at - WINDOW_WORDS), min(len(lines), at + WINDOW_WORDS)))
    return [{**lines[i], 'inside': start <= lines[i]['address'] < end, 'delay_slot_of': None} for i in sorted(kept)]


def _read_extents(net, proj, fn, image, owner, rows, near, points):
    """(window lines, [(address, text)] about this entry, scan) for a processor whose code is read a function at a
    time (Arch.boundary_facts: ARM keeps data between its instructions). `scan(row)`: that function's lines."""
    console = net.console(proj)
    start, end = fn['vram'], fn['vram'] + fn['size']

    def facts(mode_of, address, code):
        reader = arch.get(console.target_arch(mode_of)).boundary_facts
        return reader(code, address, bool(proj['big_endian'])) if reader else {'lines': [], 'notes': []}

    def raw(lo, hi):
        """The image's bytes between functions, read in this entry's mode."""
        at = owner.rom_start + lo - owner.vram
        return facts(fn, lo, image[at:at + hi - lo])['lines'] if hi > lo else []

    def scan(row):
        return facts(row, row['vram'], image[row['rom_offset']:row['rom_offset'] + row['size']])['lines']

    own = facts(fn, start, fn['target'])
    reach = 4 * WINDOW_WORDS
    others = [r for r in rows if r['id'] != fn['id']]
    before = max([owner.vram, start - reach, *(r['vram'] + r['size'] for r in others if r['vram'] + r['size'] <= start)])
    after = min([owner.vram + owner.rom_end - owner.rom_start, end + reach, *(r['vram'] for r in others if r['vram'] >= end)])
    # an entry that overlaps this one is shown by this one's own reading of the same bytes
    lines = {line['address']: line for line in raw(before, start) + raw(end, after)}
    for row in near:
        lines.update({line['address']: line for line in scan(row) if not start <= line['address'] < end})
    lines.update({line['address']: line for line in own['lines']})
    return _windows([lines[a] for a in sorted(lines)], points, start, end), own['notes'], scan


def _halfword_table_base(image, at, address, big_endian):
    """Recognise a MIPS PC capture used immediately for an indexed halfword read."""
    order = 'big' if big_endian else 'little'
    branch, delay, address_add, restore, index_add, scale_add, load = [
        int.from_bytes(image[i:i + 4], order) for i in range(at, at + 28, 4)]
    if branch >> 16 != 0x0410 or delay or address_add >> 21 != 0x13f:
        return None  # bltzal zero; nop; addiu base, ra, displacement
    base = (address_add >> 16) & 31
    if not base or base == 31 or restore != 0x0020f821:
        return None  # move ra, at
    if (index_add ^ scale_add) & 0x1f0000:
        return None  # both adds must use the same index
    for word in (index_add, scale_add):
        if word >> 26 or word & 0x7ff != 0x21 or (word >> 21) & 31 != base or (word >> 11) & 31 != base:
            return None
    if load >> 26 != 0x25 or (load >> 21) & 31 != base or load & 0xffff:
        return None
    displacement = address_add & 0xffff
    return (address + 8 + displacement - (0x10000 if displacement & 0x8000 else 0)) & 0xffffffff


def _branch_targets(fn, reader):
    """Where the branches and jumps of `fn`'s own words go (calls aside)."""
    code, big = fn['target'], 'big' if fn.get('big_endian', True) else 'little'
    facts = (reader(int.from_bytes(code[at:at+4], big), fn['vram'] + at) for at in range(0, len(code) - 3, 4))
    return {line['target'] for line in facts if line['target'] is not None and not line['call']}


def _trailing_empty_function(lines, start, end, targets=()):
    """The start of a lone `jr $ra; nop` that follows this entry's own return and its delay slot, or None.

    A compiler emits one epilogue per function, but a branch of the body may go to a second, bare return (a labs
    ends `bgez $v0` to its last `jr $ra; nop`, and splitting that off cuts a real function): `targets`, the
    addresses the body branches to, rules that out. An empty function (`void f(void) {}`, often a stub reached through a pointer table) is exactly
    `jr $ra; nop`, so one the disassembler merged onto the end of the previous function looks like this. An
    N64 display-list helper sat at 200 for a day with only that pair different while agents re-read the
    evidence; the split matched it at once."""
    at = {line['address']: line for line in lines}
    tail = [at.get(end - k) for k in (16, 12, 8, 4)]
    if end - 16 < start or None in tail or any(end - 8 <= target < end for target in targets):
        return None
    first, slot, second, nop = tail
    if not (first['return'] and second['return'] and nop['delay_slot_of'] == end - 8 and slot['delay_slot_of'] == end - 16):
        return None
    return None if nop['instruction'].split() != ['nop'] else end - 8


def _entry_in_slot(reader, image, owner, fn, rows, big_endian):
    """(address, text) when the entry is the delay slot of the word before it, and that word is this function's or the
    one before's: a `jr $ra` whose slot the entry is, or a branch into this function. No compiler starts a function
    there. The start was cut a few instructions late: the dead-looking first word was the slot of a `beq` to the
    return, and no C matched without the three words before it (one N64 overlay). Not said of a matched function,
    nor of a word no compiler writes (a branch that tests only $zero and can never go, or a target that is the
    entry itself): data before a function reads as such."""
    start, end, at = fn['vram'], fn['vram'] + fn['size'], fn['rom_offset']
    if at - 4 < owner.rom_start or fn.get('status') == 'matched':
        return None
    word = int.from_bytes(image[at - 4:at], 'big' if big_endian else 'little')
    prior = reader(word, start - 4)
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    never = op in (1, 6, 7, 22, 23) and not rs or op in (5, 21) and not rs and not rt
    inside = prior['target'] is not None and start < prior['target'] < end and not prior['call'] and not never
    if not prior['delay_slot'] or not (inside or prior['return']):
        return None
    before = max((r['vram'] + r['size'] for r in rows if r['id'] != fn['id'] and r['vram'] + r['size'] <= start),
                 default=owner.vram)
    if prior['return']:
        return start - 4, (f"The word before this entry is `{prior['instruction']}`, so the first word here is its delay slot "
                           'and belongs to the function before: that one ends four bytes later and this one starts after it.')
    where = (f'the words from {before:#x} to the entry belong to no function: it probably starts at {before:#x} '
             f'(extend_start, entry={before:#x})' if before < start else
             'the function before ends in that branch: the two are probably one (join_previous)')
    return start - 4, (f"The word before this entry is `{prior['instruction']}`, a branch into this function, so the first word "
                       f'here is its delay slot and the function starts earlier; {where}. Check what calls or points there.')


def _word_review(net, proj, fn, reader, image, owner, points, rows=()):
    """(window lines, diagnosis, evidence) for code read a word at a time, with its delay slots (MIPS)."""
    start, end = fn['vram'], fn['vram'] + fn['size']
    lines = assembly(reader, image, owner, start, end, points, proj['big_endian'])
    last = next((line for line in lines if line['address'] == end - 4), None)
    before = next((line for line in lines if line['address'] == end - 8), None)
    diagnosis = ('The final instruction requires the next instruction as its delay slot.' if last and last['delay_slot'] else
                 'This entry contains a single nop; it may be padding or an intentional instruction.' if fn['target'] == bytes(4) else
                 'The current end has no recognised terminal transfer and completed delay slot.' if repairs.reason(net.console(proj), fn) else
                 'No incomplete-end warning was detected. Review other evidence before changing this entry.')
    stub = _trailing_empty_function(lines, start, end,
                                    _branch_targets({**fn, 'big_endian': proj['big_endian']}, reader))
    if stub is not None and not (last and last['delay_slot']):
        diagnosis = (f'A complete return and its delay slot end at {stub:#x}; the `jr $ra; nop` after it is unreachable '
                     f'from this body and is most likely an empty function of its own (`void f(void) {{}}`). '
                     f'Split it off: split_function(at="{stub:#x}").')
    evidence = [{'address': end - 4, 'text': diagnosis}]
    if slot := _entry_in_slot(reader, image, owner, fn, rows, proj['big_endian']):
        fine = diagnosis.startswith('No incomplete-end')
        evidence = [{'address': slot[0], 'text': slot[1]}, *([] if fine else evidence)]
        diagnosis = slot[1] if fine else f'{slot[1]} {diagnosis}'
    if before and before['terminal'] and not (last and last['delay_slot']):
        evidence.append({'address': end - 8, 'text': 'A terminal transfer precedes the last instruction; review its delay slot and other paths.'})
    return lines, diagnosis, evidence


def read(net, slug, name):
    """Explain suspicious entries without claiming them or changing the detected layout."""
    net._rom_only(slug, 'boundary evidence')
    proj = net.project_row(slug)
    processor = arch.get(proj['arch'])
    if processor.boundary_instruction is None and processor.boundary_facts is None:
        raise NetworkError('This processor needs a boundary evidence reader (ROADMAP.md).')
    stamp = revision(net, proj, name)
    fn = dict(net._function(name, slug))
    image, segments = repairs._image(net, proj)
    start = fn['vram']; offset = fn['rom_offset']; end = start + fn['size'] if start is not None else None
    owners = [s for s in segments if offset is not None and s.rom_start <= offset < s.rom_end
              and s.vram + offset - s.rom_start == start and offset + fn['size'] <= s.rom_end
              and 0 <= s.rom_start < s.rom_end <= len(image)]
    if len(owners) != 1 or image[offset:offset+fn['size']] != fn['target']:
        raise NetworkError('Restore one unambiguous original image mapping before investigating this boundary.')
    if fn.get('gone_mark') is not None:
        raise NetworkError('This entry is archived. Undo its repair before investigating it.')
    owner = owners[0]; reader = processor.boundary_instruction
    rows = [r for r in repairs._rows(net, proj) if r['gone_mark'] is None
            and r['rom_offset'] is not None and r['vram'] is not None
            and owner.rom_start <= r['rom_offset'] < r['rom_offset'] + r['size'] <= owner.rom_end
            and r['vram'] - owner.vram == r['rom_offset'] - owner.rom_start]
    # (Thumb functions start on four bytes: two bytes of filler after the one before)
    previous = [r for r in rows if 0 <= start - r['vram'] - r['size'] < 4 and r['id'] != fn['id'] and r['unit'] == fn['unit']]
    following = [r for r in rows if 0 <= r['vram'] - end < 4 and r['id'] != fn['id'] and r['unit'] == fn['unit']]
    overlap = [r for r in rows if r['id'] != fn['id'] and r['vram'] < end and start < r['vram'] + r['size']]
    neighbours = previous + following + overlap
    points = [start, end] + [r['vram'] for r in previous]
    if reader is not None:
        # What the extent holds, from its own flow (other processors' readers say it in `notes` below).
        held = extent_entries.notes(net, proj, fn)
        points += [at for at, _ in held if at not in points][:4]
        lines, diagnosis, evidence = _word_review(net, proj, fn, reader, image, owner, points, rows)
        if held:
            evidence = [{'address': at, 'text': text} for at, text in held] + evidence[1:]
            diagnosis = ' '.join(text for _, text in (held if len(held) == 1 else (held[0], held[-1])))
    else:
        lines, notes, scan = _read_extents(net, proj, fn, image, owner, rows, neighbours, points)
        # (the first note is the diagnosis; the page and the agent read each beside its address)
        evidence = [{'address': at, 'text': text} for at, text in notes] or [
            {'address': start, 'text': 'No incomplete-end warning was detected. Review other evidence before changing this entry.'}]
        diagnosis = evidence[0]['text']
    if previous:
        evidence.append({'address': start, 'text': 'There is an adjacent preceding entry. Adjacency alone does not establish shared ownership.'})
    for row in overlap:
        evidence.append({'address': max(start, row['vram']),
                         'text': f"Extent overlaps {row['name']}. Compare the entries against the original image."})
    edges = []; words = 0; limited = False
    table_points = []
    entry_points = {r['vram'] for r in neighbours}
    # Scan mapped original bytes, not candidate disassembly. Unknown indirect edges remain unknown.
    for row in sorted(rows, key=lambda r: (r['id'] != fn['id'], abs(r['vram'] - start))):
        for at, ins in _instructions(row, reader, image, owner, proj['big_endian']) if reader else (
                (owner.rom_start + line['address'] - owner.vram, line) for line in scan(row)):
            if words >= EDGE_WORD_LIMIT or len(edges) >= EDGE_LIMIT:
                limited = True; break
            address = owner.vram + at - owner.rom_start
            words += 1
            dest = ins['target']
            if (proj['arch'] == 'mips' and dest == start and at + 28 <= row['rom_offset'] + row['size']
                    and _halfword_table_base(image, at, address, proj['big_endian']) == start):
                evidence.append({'address': address, 'text': 'This branch cannot be taken. It captures the PC, '
                                 'then the following instructions use this entry address as a halfword table base.'})
                table_points.append(address)
                continue
            if dest is not None and (dest in entry_points or start - 32 <= dest <= end + 32 or start <= address < end and not start <= dest < end):
                edges.append({'from': address, 'to': dest, 'function': row['name'],
                              'kind': 'call' if ins['call'] else 'branch', 'instruction': ins['instruction']})
        if limited: break
    if table_points:
        lines = assembly(reader, image, owner, start, end, points + table_points, proj['big_endian'])
    symbols = [dict(r) for r in net.project_store(proj['id']).all('SELECT name,address,size,kind FROM symbols WHERE project_id=? '
                 'AND address>=? AND address<=? ORDER BY address,name LIMIT 80', proj['id'], start-32, end+32)]
    if stamp != revision(net, proj, name) or _project_inputs(net.project_row(slug)) != _project_inputs(proj):
        raise NetworkError('The project changed while reading boundary evidence. Read the evidence again.')
    return {'function': name, 'start': start, 'end': end, 'size': fn['size'], 'diagnosis': diagnosis,
            'segment': {'name': owner.name, 'start': owner.vram, 'end': owner.vram + owner.rom_end - owner.rom_start},
            'neighbours': [{'name': r['name'], 'start': r['vram'], 'end': r['vram']+r['size'], 'status': r['status']} for r in neighbours],
            'evidence': evidence, 'assembly': lines, 'edges': edges, 'symbols': symbols,
            'limits': f'Scanned {words} mapped instructions in this segment; ' +
                      ('scan limit reached. ' if limited else '') +
                      'Indirect calls, raw gaps, other segments and unmapped overlays are not resolved. No observed caller is not proof of padding. Symbols may be generated.',
            'revision': stamp, 'image': repairs._digest(image)}
