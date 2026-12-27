"""Explicitly reviewed extensions into raw binary; never automatic discovery or target editing."""
import copy


def restore_cut_banks(config, *, restored=None):
    """Rejoin redundant fragments that cut a scoped bank before its own children.

    Old split configurations can contain top-level discoveries inside a code bank,
    truncating that bank even though its original children continue afterwards.
    Only discard plain fragments with the same mapping and compatible scope. This
    operates on the export copy; the project file itself stays untouched.
    """
    result = copy.deepcopy(config)
    segments = result.get('segments', [])
    index = 0
    while index < len(segments):
        bank = segments[index]
        if not isinstance(bank, dict) or bank.get('type') != 'code' or not bank.get('exclusive_ram_id'):
            index += 1
            continue
        children = bank.get('subsegments') or []
        starts = [child[0] for child in children if isinstance(child, list) and child and isinstance(child[0], int)]
        if not starts or index + 1 >= len(segments):
            index += 1
            continue
        def start(segment):
            return segment[0] if isinstance(segment, list) and segment else segment.get('start') if isinstance(segment, dict) else None
        next_start = start(segments[index + 1])
        if not isinstance(next_start, int) or max(starts) < next_start:
            index += 1
            continue
        end_index = next((i for i in range(index + 1, len(segments))
                          if isinstance(start(segments[i]), int) and start(segments[i]) > max(starts)), None)
        if end_index is None:
            index += 1
            continue
        fragments = segments[index + 1:end_index]
        delta = bank['vram'] - bank['start']
        def redundant(fragment, delta=delta, scope=bank['exclusive_ram_id']):
            if not isinstance(fragment, dict) or fragment.get('type') not in ('bin', 'code'):
                return False
            if fragment['type'] == 'bin':
                return set(fragment) <= {'type', 'start', 'name'}
            subs = fragment.get('subsegments') or []
            return (fragment.get('vram', 0) - fragment['start'] == delta
                    and fragment.get('exclusive_ram_id', scope) == scope
                    and set(fragment) <= {'type', 'start', 'name', 'vram', 'subsegments', 'exclusive_ram_id',
                                           'symbol_name_format', 'symbol_name_format_no_rom'}
                    and len(subs) == 1 and isinstance(subs[0], list) and len(subs[0]) >= 2
                    and subs[0][0] == fragment['start'] and subs[0][1] == 'c')
        if fragments and all(redundant(fragment) for fragment in fragments):
            if restored is not None:
                restored.append((bank['start'], next_start, start(segments[end_index])))
            del segments[index + 1:end_index]
        index += 1
    return result


def restore_matched_entries(config, functions, restored, *, only_matched=True):
    """Keep selected entries visible in a code bank Splat may otherwise miss."""
    for bank_start, tail_start, bank_end in restored:
        bank = next(s for s in config['segments'] if isinstance(s, dict) and s.get('start') == bank_start)
        subs = bank.get('subsegments', [])
        originals = [list(s) for s in subs if isinstance(s, list) and len(s) >= 2 and isinstance(s[0], int)]
        for fn in functions:
            row = dict(fn)
            lo, size, vram = row.get('rom_offset'), row.get('size'), row.get('vram')
            if ((only_matched and row.get('status') != 'matched') or type(lo) is not int or type(size) is not int
                    or type(vram) is not int or size <= 0 or not tail_start <= lo < lo + size <= bank_end
                    or bank['vram'] + lo - bank_start != vram):
                continue
            hi = lo + size
            current = [s for s in subs if isinstance(s, list) and len(s) >= 2 and isinstance(s[0], int)]
            source = max((s for s in current if s[0] <= lo), key=lambda s: s[0], default=None)
            original = max((s for s in originals if s[0] <= lo), key=lambda s: s[0], default=None)
            if (source is None or original is None or source[1] not in ('c', 'bin', 'hasm')
                    or any(lo < s[0] < hi and s[1] != source[1] for s in current)):
                continue
            parent = max((s for s in originals if s[0] <= lo and s[1] == 'c' and len(s) > 2),
                         key=lambda s: s[0], default=None)
            for at in (lo, hi):
                if at == bank_end:
                    continue
                previous = next((s for s in current if s[0] == at), None)
                if previous is not None and not (at == lo and previous[1] == 'bin'):
                    continue
                prefix = str(parent[2] if parent else bank.get('name', 'code'))
                directory, _, basename = prefix.rpartition('/')
                stem = f'{basename[:180]}_{at:06X}'
                name = f'{directory}/{stem}' if directory else stem
                used = {s[2] for s in subs if isinstance(s, list) and len(s) > 2}
                suffix = 1
                while name in used:
                    name = f'{directory}/{stem}_{suffix}' if directory else f'{stem}_{suffix}'
                    suffix += 1
                kind = 'c' if at == lo else original[1]
                if previous is None:
                    subs.append([at, kind, name])
                else:
                    previous[1:] = [kind, name]
            def offset(sub, bank_start=bank_start, bank=bank):
                if isinstance(sub, list) and sub:
                    return sub[0]
                if isinstance(sub, dict):
                    if isinstance(sub.get('start'), int):
                        return sub['start']
                    if isinstance(sub.get('vram'), int):
                        return bank_start + sub['vram'] - bank['vram']
                return float('inf')
            subs.sort(key=offset)


def declare_entries_in_data(config, functions):
    """Declare recorded functions that sit in a data range as code, keeping the rest of the range as data.

    Boundary decisions can find functions inside what the split file still calls data (LEGO Racers: 16 matched
    ones behind a graphics microcode image). Splat then lists none of them, before or after a change, and a staged
    split that has to keep every recorded function refused every addition to the project.
    """
    from .export import _segments
    result = copy.deepcopy(config)
    banks = {s['start']: s for s in result['segments'] if isinstance(s, dict) and s.get('type') == 'code'
             and s.get('subsegments')}
    for bounds in _segments(result):
        bank, end = banks.get(bounds['start']), bounds.get('end')
        if bank is None or end is None:
            continue
        subs = bank['subsegments']
        for row in sorted(map(dict, functions), key=lambda r: r.get('rom_offset') or 0):
            lo, size = row.get('rom_offset'), row.get('size')
            if (type(lo) is not int or not size or not bounds['start'] <= lo < lo + size <= end
                    or bank['vram'] + lo - bounds['start'] != row.get('vram')):
                continue
            listed = [s for s in subs if isinstance(s, list) and len(s) >= 2 and type(s[0]) is int]
            covering = max((s for s in listed if s[0] <= lo), key=lambda s: s[0], default=None)
            if covering is None or covering[1] not in ('data', 'rodata', '.data', '.rodata'):
                continue
            hi, kind = lo + size, covering[1]
            inside = [s for s in listed if lo <= s[0] < hi]
            if any(s[1] != kind for s in inside):
                continue
            for s in inside:
                subs.remove(s)
            subs.append([lo, 'c', f"{bank.get('name', 'code')}_{lo:06X}"])
            if hi < end and not any(isinstance(s, list) and s and s[0] == hi for s in subs):
                subs.append([hi, kind, f"{bank.get('name', 'code')}_{kind.lstrip('.')}_{hi:06X}"])
            subs.sort(key=lambda s: s[0] if isinstance(s, list) else s.get('start', float('inf')))
    return result


def covered(segments, lo, hi, vram):
    """The catalog's segments (rom_start, rom_end, vram, ...) with [lo, hi) at `vram` inside one of them.

    An import can give each recovered body a segment of its own and leave the bytes between two of them to none. A
    function found there grows the segment that ends where it starts, taking over the later ones it runs through, or
    becomes a segment with the scope of the one before it. Unchanged when a segment has it, or when it would cross
    another mapping."""
    delta = vram - lo
    if any(s['rom_start'] < hi and lo < s['rom_end'] and s['vram'] - s['rom_start'] != delta for s in segments):
        return segments
    if any(s['rom_start'] <= lo and hi <= s['rom_end'] for s in segments):
        return segments
    inside = [s for s in segments if lo <= s['rom_start'] < s['rom_end'] <= hi]
    if any(s['rom_start'] < hi and lo < s['rom_end'] and s not in inside for s in segments):
        return segments
    rest = [dict(s) for s in segments if s not in inside]
    before = max((s for s in rest if s['rom_end'] <= lo and s['vram'] - s['rom_start'] == delta),
                 key=lambda s: s['rom_end'], default=None)
    if before is None:
        return segments
    if before['rom_end'] == lo:
        before['rom_end'] = hi
    else:
        rest.append({**before, 'name': f'code_{vram:08X}', 'rom_start': lo, 'rom_end': hi, 'vram': vram})
    return sorted(rest, key=lambda s: s['rom_start'])


def _raw_gap_segments(config, functions):
    """Give functions recorded in a raw gap between two code parents a parent (in place), as `covered` does.

    split_function adds a function an import left between two recovered bodies. Its bytes are `bin` in the split file,
    and one such function refused every export of the project and every search for more."""
    from .export import _segments
    recorded = [r for r in map(dict, functions) if type(r.get('rom_offset')) is int and type(r.get('vram')) is int
                and r.get('size')]
    parents = _segments(config)
    for row in sorted(recorded, key=lambda r: r['rom_offset']):
        lo, vram = row['rom_offset'], row['vram']
        hi = lo + row['size']
        index = next((i for i, s in enumerate(parents) if s['end'] is not None and s['start'] <= lo < s['end']), None)
        if index is None or parents[index].get('type') != 'bin':
            continue
        def mapped(s, delta=vram - lo):
            return s.get('type') == 'code' and type(s.get('vram')) is int and s['vram'] - s['start'] == delta
        before = next((s for s in reversed(parents[:index]) if mapped(s)), None)
        last = next((i for i, s in enumerate(parents) if s['end'] is not None and s['start'] < hi <= s['end']), None)
        if before is None or last is None or any(not mapped(s) or s['end'] > hi for s in parents[index + 1:last + 1]
                                                 if s.get('type') != 'bin'):
            continue
        raw = config['segments']
        def at(s):
            return s.get('start') if isinstance(s, dict) else s[0] if isinstance(s, list) and s else None
        own = next(s for s in raw if at(s) == before['start'])
        end = parents[last]['end']
        raw[:] = [s for s in raw if not (type(at(s)) is int and lo <= at(s) < hi)]
        if before['end'] != lo:
            name = f'code_{vram:08X}'
            if any(isinstance(s, dict) and s.get('name') == name for s in raw):
                name += f'_{lo:X}'
            segment = {'name': name, 'type': 'code', 'start': lo, 'vram': vram, 'subsegments': [[lo, 'c', name]]}
            if scope := own.get('exclusive_ram_id'):
                segment.update(exclusive_ram_id=scope, symbol_name_format=f'$VRAM_{name}',
                               symbol_name_format_no_rom=f'$VRAM_{name}')
            raw.append(segment)
        if hi < end:
            raw.append({'type': 'bin', 'start': hi})
        raw.sort(key=lambda s: at(s) if type(at(s)) is int else -1)
        parents = _segments(config)


def extend_config(config, functions):
    """Extend only a code parent's immediate raw tail, stopping before the next parent.

    No data/rodata child is consumed and no independent code mapping is crossed.
    The caller must already have validated original bytes and reviewed the extent.
    """
    from .export import ExportError, _segments
    result=copy.deepcopy(config)
    _raw_gap_segments(result, functions)
    for fn in functions:
        parents=_segments(result)
        rom = dict(fn).get('rom_offset')
        owner=next((s for s in parents if s.get('type')=='code' and 'vram' in s and s['end'] is not None
                    and s['vram']<=fn['vram']<s['vram']+s['end']-s['start']
                    and (rom is None or rom == s['start'] + fn['vram'] - s['vram'])),None)
        if owner is None:
            name = dict(fn).get('name') or f"function at 0x{fn['vram']:X}"
            where = f' at ROM offset 0x{rom:X}' if isinstance(rom, int) else ''
            raise ExportError(f'{name}{where} has no matching code segment. Review its ROM-to-memory mapping.')
        end=owner['start']+fn['vram']-owner['vram']+fn['size']
        if end<=owner['end']:continue
        raw=result['segments'];i=next(i for i,s in enumerate(raw) if isinstance(s,dict) and s.get('start')==owner['start'])
        if i+1>=len(raw):raise ExportError('No raw tail follows the reviewed code parent.')
        tail=raw[i+1];next_end=parents[next(j for j,s in enumerate(parents) if s['start']==owner['start'])+1]['end']
        if not isinstance(tail,dict) or tail.get('type')!='bin' or next_end is None or end>next_end:
            raise ExportError('The reviewed extent crosses another code/data parent; review it separately.')
        if end==next_end:raw.pop(i+1)
        else:tail['start']=end
    return result
