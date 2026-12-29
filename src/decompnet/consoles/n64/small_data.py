"""An N64 game's $gp, when its code keeps small data relative to it.

Most don't ($gp stays unused under `-G0`); the ROM header says nothing either way. The evidence is the code's own: every
`lui $gp; addiu $gp, $gp` pair gives the same address, and loads or stores go through $gp.
"""
from __future__ import annotations

import json
from pathlib import Path

GP = 28
MEMORY = {32, 33, 35, 36, 37, 39, 40, 41, 43, 49, 53, 55, 57, 61, 63}
AHEAD = 8  # instructions from the `lui $gp` to the half that completes it
ACCESSES = 32  # loads and stores through $gp at least: a game that keeps small data there has hundreds; data read as code has a few


def find_gp(image: bytes, segments: list) -> int:
    """The address every pair in the game's code gives $gp, or 0 (none, two different ones, or $gp never used)."""
    values, used = set(), 0
    for segment in segments:
        code = image[segment.rom_start:segment.rom_end]
        words = memoryview(code[:len(code) & ~3]).cast('I').tolist()
        words = [int.from_bytes(w.to_bytes(4, 'little'), 'big') for w in words]
        for i, word in enumerate(words):
            op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
            if op in MEMORY and rs == GP:
                used += 1
            if op != 15 or rt != GP or rs:
                continue
            for later in words[i + 1:i + 1 + AHEAD]:
                if later >> 26 in (9, 13) and later >> 21 & 31 == GP == later >> 16 & 31:
                    low = later & 0xffff
                    if later >> 26 == 9 and low & 0x8000:
                        low -= 0x10000
                    values.add(((word & 0xffff) << 16) + low & 0xffffffff if later >> 26 == 9 else (word & 0xffff) << 16 | low)
                    break
    found = values.pop() if used >= ACCESSES and len(values) == 1 else 0
    return found if 0x80000000 <= found < 0x80800000 else 0  # in the console's RAM: else data that reads as code


def record(net, slug: str, log=print) -> int:
    """A project imported before this gets its $gp once, from its ROM (Console.on_start)."""
    from ...rom.split import saved_segments

    proj = net.project_row(slug)
    cfg = json.loads(proj['config'])
    if cfg.get('gp') or 'gp_read' in cfg or cfg.get('kind') != 'rom' or not cfg.get('segments'):
        return 0
    path = Path(proj['root']) / (cfg.get('rom') or {}).get('file', 'rom.z64')
    if not path.is_file():
        return 0
    found = find_gp(path.read_bytes(), saved_segments(cfg))
    with net.project_store(proj['id']).tx() as db:
        latest = json.loads(db.execute('SELECT config FROM projects WHERE id=?', (proj['id'],)).fetchone()['config'])
        latest['gp_read'] = True
        if found:
            latest['gp'] = found
        db.execute('UPDATE projects SET config=? WHERE id=?', (json.dumps(latest), proj['id']))
    if found:
        net.bump_generation(proj['id'])
        log(f'This game keeps small data $gp-relative ($gp 0x{found:08X}): listings name those globals now')
    return found
