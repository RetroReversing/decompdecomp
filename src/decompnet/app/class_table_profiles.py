"""The C++ profile of a matched function that sits in the same class table as an open one.

IDO's NCC writes a class's virtual functions as entries of eight bytes, `{s16 delta; s16 index; function}` with the index 0.
A function whose address is in such an entry is a C++ method, whatever its own code looks like, and a matched method in the
same table, or a table right beside it, was built from the same file or its neighbour. An N64 flight game's update method
was in eight such tables beside a matched one's class methods, with nothing in its own code to say so: ten agents
released it unscored under `ido-7.1`, and a typed method was exact under the neighbour's `ido-7.1-ncc` with
`-Wab,-r4300_mul`.

The ROM is searched for the function's address. Where the same address belongs to another overlay's function too, the
table may be that one's: like every profile probe this only says what to try, and the judge's linked verdict decides."""
from __future__ import annotations

import struct
from collections import Counter

ENTRY = 8
REACH = 48  # entries read either way from the function's own
OCCURRENCES = 64  # tables read
MULTIPLY = '-Wab,-r4300_mul'  # (the VR4300 multiply workaround: files of one game differ in it, and only it)


def table_functions(rom: bytes, vram: int, big_endian: bool = True) -> list[int]:
    """The addresses in class tables that hold `vram`, the nearest entries first; [] when none does."""
    order = '>' if big_endian else '<'
    needle, entry = struct.pack(order + 'I', vram), struct.Struct(order + 'hHI')

    def read(offset):
        """The function of the entry at `offset`, 0 for an empty one, None when it isn't one."""
        if offset < 0 or offset + ENTRY > len(rom):
            return None
        _, index, function = entry.unpack_from(rom, offset)
        return function if not index and (not function or function >> 28 == 8 and not function & 3) else None

    found, at, seen = [], rom.find(needle), 0
    while at >= 0 and seen < OCCURRENCES:
        own = at - (ENTRY - 4)
        if at % 4 == 0 and read(own) == vram:
            seen += 1
            for step in (ENTRY, -ENTRY):
                empty = 0
                for k in range(1, REACH + 1):
                    function = read(own + step * k)
                    empty = 0 if function else empty + 1
                    if function is None or empty > 1:  # (a table starts with one empty entry; zeros are no table)
                        break
                    if function and function != vram:
                        found.append((k, function))
        at = rom.find(needle, at + 1)
    return list(dict.fromkeys(function for _, function in sorted(found)))


def neighbour(net, proj, fn, own) -> tuple[dict, str] | None:
    """(profile, the matched function's name) of the C++ profile most matched functions in this one's class tables use,
    or None: not an IDO C function, no table holds it, or none of the others in it is matched as C++."""
    from ..project import compiler_for
    from . import cpp_adapt
    row, project = dict(fn), dict(proj)
    toolchain = (own or {}).get('toolchain') or ''
    if (project.get('arch', 'mips') != 'mips' or not toolchain.startswith('ido-') or own.get('cmd')
            or cpp_adapt.applies(toolchain) or not row.get('vram') or not hasattr(net, '_rom')):
        return None
    cfg = net.cfg(proj)
    profiles = [*(cfg.get('function_compilers') or {}).values(), *(cfg.get('compiler_ranges') or []), cfg.get('compiler') or {}]
    if not any(cpp_adapt.applies(p.get('toolchain') or '') for p in profiles):
        return None
    beside = table_functions(net._rom(proj)[0], row['vram'], bool(project.get('big_endian', True)))
    if not beside:
        return None
    matched = net.project_store(proj['id']).all(
        f"SELECT name,vram,rom_offset FROM functions WHERE project_id=? AND status='matched' "
        f"AND vram IN ({','.join('?' * len(beside))})", proj['id'], *beside)
    votes, names = Counter(), {}
    for near in sorted(matched, key=lambda r: beside.index(r['vram'])):
        profile = compiler_for(cfg, near['vram'], near)
        if not profile.get('cmd') and cpp_adapt.applies(profile.get('toolchain') or ''):
            flags = profile['flags']
            key = (profile['toolchain'], tuple(flags.split() if isinstance(flags, str) else flags))
            votes[key] += 1
            names.setdefault(key, near['name'])
    if not votes:
        return None
    (toolchain, flags), _ = votes.most_common(1)[0]
    return {'toolchain': toolchain, 'flags': list(flags)}, names[toolchain, flags]


def candidates(found) -> list[tuple[dict, str]]:
    """[(profile, why)] to try for `neighbour`'s answer: the matched method's, and that with the multiply workaround the
    other way round."""
    if not found:
        return []
    profile, name = found
    flags = profile['flags']
    other = [f for f in flags if f != MULTIPLY] if MULTIPLY in flags else [*flags, MULTIPLY]
    why = f'its address is in a C++ class table beside {name}, matched with this profile'
    return [(profile, why), ({**profile, 'flags': other},
                             why + (' without' if MULTIPLY in flags else ' and') + f' {MULTIPLY}')]
