"""Locate an omitted MIPS call whose argument and preceding store have linked evidence."""
from ..arch.mips import JAL, jump_target
from ..arch.mips_flow import Flow
from ..arch.mips_profile_evidence import words_of
from ..rom.match import R_MIPS_26
from .sdk_nested_formatter import _relocations


def _flow(row, big_endian):
    code = row['target']
    if not code or len(code) % 4 or len(code) > 1024:
        return None
    # ROM target words already include their linked immediate fields.
    return Flow(words_of(code, big_endian), {}, row['vram'])


def _address(base, offset):
    if base[0] == 'int':
        return (base[1] + offset) & 0xffffffff
    return None


def _callee_uses(callee, stored):
    reads_store = any(kind[0] == 4 and _address(base, offset) == stored
                      for kind, base, offset in callee.loads.values())
    stores_argument = any(value == ('param', 0) and _address(base, offset) is not None
                          for _, base, offset, value in callee.stores.values())
    return reads_store and stores_argument


def hints(net, proj, fn, comparison):
    """Report reaching values and memory agreement. Source types still need verification."""
    missing = comparison.get('missing_calls')
    if not missing or not net.is_rom(proj):
        return []
    big_endian = net.cfg(proj).get('big_endian', net.console(proj).big_endian)
    caller = _flow(fn, big_endian)
    if not caller:
        return []
    store = net.project_store(proj['id'])
    relocs = _relocations(fn)

    def destination(at):
        return jump_target(caller.words[at], fn['vram'] + at * 4)

    result = []
    for at, args in sorted(caller.calls.items()):
        argument = args.get(0)
        if not argument or argument[0] != 'call' or argument[2]:
            continue
        origin = argument[1]
        if not 0 <= origin < at or any(caller.words[i] >> 26 != JAL for i in (origin, at)):
            continue
        previous = caller.stores.get(at - 1)
        if not previous or previous[0] != (4, False):
            continue
        _, base, offset, _ = previous
        stored = _address(base, offset)
        if stored is None:
            continue
        address = destination(at)
        if (relocs.get((at * 4, R_MIPS_26)) != address
                or relocs.get((origin * 4, R_MIPS_26)) != destination(origin)):
            continue
        matches = store.all(
            'SELECT name,target,vram,relocs FROM functions WHERE project_id=? '
            'AND vram=? AND gone_mark IS NULL LIMIT 2', proj['id'], address,
        )
        if len(matches) != 1:
            continue
        callee = matches[0]
        name = callee['name']
        encoded = address & 0x0fffffff
        spellings = (name, f'0x{address:x}', f'0x{encoded:x}', f'.L{encoded:x}')
        if not any(missing.get(spelling) == 1 and comparison['target']['calls'].count(spelling) == 1
                   for spelling in spellings):
            continue
        body = _flow(callee, big_endian)
        if body and _callee_uses(body, stored):
            result.append(
                f'Missing call {name} at +0x{at * 4:x}: target a0 carries the integer result of the '
                f'call at +0x{origin * 4:x} across intervening code. The callee reads the word '
                f'stored immediately before the call (0x{stored:08x}) and stores the incoming '
                'argument. Check that the source retains the earlier result and calls this helper '
                'after publishing the word. Verify the declaration and judge any source change.'
            )
            if len(result) == 4:
                break
    return result
