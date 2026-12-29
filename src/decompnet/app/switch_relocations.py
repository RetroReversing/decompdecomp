"""Recover checked jump table references from an unannotated MIPS ROM body."""

import json
import time
from dataclasses import replace

from ..arch.mips_indirect import jump_table
from ..network import NetworkError
from ..rom.match import R_MIPS_HI16, R_MIPS_LO16


def recover(net, proj, row, target):
    """Keep the target bytes and existing references, adding only proven table pairs."""
    if proj['arch'] != 'mips' or row['rom_offset'] is None or not 0 < len(target.code) <= 65536:
        return target
    image, segments = net._rom(proj)
    start = row['rom_offset']
    end = start + len(target.code)
    owners = [segment for segment in segments if segment.rom_start <= start < end <= segment.rom_end
              and segment.vram + start - segment.rom_start == target.vram]
    if len(owners) != 1 or image[start:end] != target.code:
        return target

    existing = {off: (kind, addr) for off, kind, addr in target.relocs}
    proven = []
    code = target.code
    for off in range(24, len(code) - 7, 4):
        word = int.from_bytes(code[off:off + 4], target.order)
        if word & 0xfc1fffff != 8 or word >> 21 & 31 == 31:
            continue
        witness = jump_table(code, 0, len(code), target.vram, off, target.order)
        if not witness or 'address_pair' not in witness:
            continue
        if not net.cfg(proj).get('rom', {}).get('sha1'):
            # Older project fixtures can have no image identity. Leave their
            # raw recovery available without synthesizing references.
            return target
        reader = net.reader(proj, row)
        if owners[0].exclusive_ram_id:
            # A different bank can hold the same virtual address.
            reader = getattr(reader, 'own_image', None)
            if reader is None:
                return target
        try:
            witness = jump_table(code, 0, len(code), target.vram, off, target.order, reader=reader)
        except NetworkError:
            continue
        if not witness or witness['state'] != 'validated':
            continue
        address = witness['table_address']
        if address % 4 or (address < target.vram + len(code) and
                           target.vram < address + witness['entry_count'] * 4):
            continue
        high, low = witness['address_pair']
        wanted = [(high, R_MIPS_HI16, address), (low, R_MIPS_LO16, address)]
        if any(off in existing and existing[off] != (kind, addr) for off, kind, addr in wanted):
            continue
        for off, kind, addr in wanted:
            if off not in existing:
                existing[off] = (kind, addr)
                proven.append((off, kind, addr))
    return replace(target, relocs=sorted([*target.relocs, *proven])) if proven else target


def repair_open(net, slug, name):
    """Operator-requested repair of relocation metadata on one unclaimed open entry."""
    net._rom_only(slug, 'recover switch relocations')
    if net._link(slug) is not None or slug in net.rooms:
        raise NetworkError('Leave the shared room before recovering switch relocations.')
    proj = net.project_row(slug)
    if not net.is_rom(proj) or proj['arch'] != 'mips':
        raise NetworkError('Switch relocation recovery requires a mapped MIPS ROM project.')
    row = net._function(name, slug)
    if row['status'] != 'open' or row['gone_mark'] is not None:
        raise NetworkError('Choose an open function in the current ROM.')
    target = net._rom_target(row)
    updated = recover(net, proj, row, target)
    if updated is target:
        return {'function': row['name'], 'added': []}

    with net.project_store(proj['id']).tx() as db:
        current = db.execute('SELECT * FROM functions WHERE id=?', (row['id'],)).fetchone()
        config = db.execute('SELECT config FROM projects WHERE id=?', (proj['id'],)).fetchone()
        guarded = ('name', 'status', 'gone_mark', 'vram', 'rom_offset', 'size', 'target', 'relocs')
        if current is None or any(current[key] != row[key] for key in guarded) or config['config'] != proj['config']:
            raise NetworkError('The function or its mapping changed. Review the current function and try again.')
        if db.execute('SELECT 1 FROM claims WHERE function_id=? AND expires_at>?',
                      (row['id'], time.time())).fetchone():
            raise NetworkError('Release this function’s claim before recovering switch relocations.')
        db.execute('UPDATE functions SET relocs=? WHERE id=?', (json.dumps(updated.to_json()), row['id']))
        net._event(db, proj['id'], None, 'boundary', f"Recovered switch relocations for {row['name']}.")
    from .boundary_repairs import _invalidate

    _invalidate(net, proj)
    return {'function': row['name'], 'added': [ref for ref in updated.to_json() if tuple(ref) not in target.relocs]}
