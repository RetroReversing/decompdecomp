"""What a function's extent really holds: follow its own flow, and say what the words nothing reaches are.

`entry_fixes` settles an end only when other code points at the function that was swallowed. A game's callbacks,
thread bodies and static constructors are reached through pointers the relocations may never show, so an extent kept
two to a dozen functions and agents wrote C for the first one that could never match (one N64 function sat at 18,705
over hundreds of compiles, another at 960 over 36 attempts; each matched at the first compile once it was cut).

`pieces` walks the branches, jumps, resolved switches and returns (with their delay slots) from the first word. What
the walk never reaches after its last word is read piece by piece:
  epilogue  gives back this function's own frame: the dead return a compiler writes after `for (;;)`. Its own.
  zeros     `nop`s between entries.
  function  opens a frame on its first word and gives exactly that frame back.
  late      the same after a few loads the scheduler put above the frame.
  leaf      no frame, ends on its return, reads nothing a caller leaves undefined.
  stub      `jr $ra` that only sets a value in its delay slot (`return 0;`).
  empty     `jr $ra; nop`. IDO also leaves one after a body's last `return`, which is then the body's own.
  start     opens a frame, but its own end could not be followed (a switch whose table is not known).
  stray     one to three words that contradict being code, right before a frame.
  code      flow that closes, of no shape above.
  leftover  anything else: data, or copies of other code the linker left.
An extent whose own flow is not fully known (a tail jump out of it, an unresolved switch, an invalid word) has no
pieces: nothing is said rather than guessed.

Certain enough to split by itself (`certain`): only a `function` right after the body, or a `late` one or `leaf` that
other code points at, with no instruction a compiler never emits. A matched function's extent is proven by the judge,
so a piece found in one is a false alarm: over 227,133 matched functions of 230 MIPS ROM projects there were none of
any kind but its own epilogues and 35 `empty` ones, all IDO's (docs/learnings/finding/extent-contents.md). Everything
else is a finding in get_boundary_evidence and the brief with the exact change to propose, never applied here.

Two findings about the start, never applied either:
  too early  the first one to three words can't be code of this function (half of an unaligned doubleword pair, or a
             register nobody set) and the words after them read as a whole function;
  too late   the first straight line reads a register or a floating-point condition nobody set, and the words just
             before the entry, which belong to no function's flow, set exactly those: the scheduler moved a load and
             a compare above the frame and the import started the function at the frame.

MIPS ROM projects, as every boundary repair here is (boundary_repairs._supported). The other processors' readers say
what they see in their own words (Arch.boundary_facts), and a project-mode extent is its build's.
"""
import json
from dataclasses import dataclass

import rabbitizer

from ..arch.mips import JR_RA
from ..arch.mips_gaps import extent
from ..arch.mips_indirect import jump_table, signed
from . import entry_fixes as fixes

MAX_TABLES = 8  # what arch.mips_gaps.extent follows in one function
MAX_LEAD = 8  # words before the frame the scheduler may have filled (a load, a zero, a compare and its nops)
MAX_LISTED = 12  # pieces named in one note
SEPARATE = ('function', 'late', 'leaf', 'stub', 'empty', 'start', 'code')
# half of an unaligned doubleword access -> the other half, always emitted beside it
UNALIGNED_HALF = {0x1A: 0x1B, 0x1B: 0x1A, 0x2C: 0x2D, 0x2D: 0x2C}


@dataclass(frozen=True)
class Piece:
    start: int  # word index of its first word, and just past its last
    end: int
    kind: str


def _tables(code, vram, order, read):
    """{offset of a `jr`: the offsets its table's entries jump to}, for every switch whose table `read` can prove."""
    out = {}
    for at in range(24, len(code) - 7, 4):
        word = int.from_bytes(code[at:at + 4], order)
        if word & 0xFC1FFFFF != 8 or word == JR_RA:
            continue
        table = jump_table(code, 0, len(code), vram, at, order, reader=read)
        targets = (table['targets'] if table and table['state'] == 'validated' else
                   _hoisted_table(fixes._words(code, order == 'big'), at // 4, vram, order, read))
        if targets:
            out[at] = [target - vram for target in targets]
    return out


def _hoisted_table(words, at, vram, order, read):
    """The targets of the switch at words[at] when its table's address was built before a loop, in a register of its
    own (`jump_table` wants the `lui` beside the load), or None. Its base must have one writer before the jump, a
    `lui`/`addiu` pair, and every entry the range check allows must land inside the function; entries past the
    check that also do are followed too, which can only make the function longer."""
    window = range(at - 1, max(-1, at - 9), -1)
    reg = words[at] >> 21 & 31
    load = next((words[i] for i in window if words[i] >> 26 == 0x23 and words[i] >> 16 & 31 == reg), None)
    bound = next((words[i] & 0xFFFF for i in window if words[i] >> 26 == 0x0B), 0)
    add = load and next((words[i] for i in window if words[i] & 0xFC0007FF == 0x21
                         and words[i] >> 11 & 31 == load >> 21 & 31), None)
    if not add or not 2 <= bound <= 256:
        return None
    for base in (add >> 21 & 31, add >> 16 & 31):
        wrote = [i for i in range(at) if fixes._regs(rabbitizer.Instruction(words[i]))[1] == base]
        if len(wrote) == 2 and words[wrote[0]] >> 26 == 0x0F:
            wrote = wrote[1:]  # (the pair in one register)
        low = words[wrote[0]] if len(wrote) == 1 else 0
        if low >> 26 != 9:
            continue
        high = next((words[i] for i in range(wrote[0] - 1, -1, -1)
                     if fixes._regs(rabbitizer.Instruction(words[i]))[1] == low >> 21 & 31), 0)
        if high >> 26 != 0x0F:
            continue
        table = ((high & 0xFFFF) << 16) + signed(low) + signed(load)
        targets = []
        while len(targets) < 256:
            data = read(table + 4 * len(targets), 4)
            target = int.from_bytes(data, order) if data and len(data) == 4 else 1
            if target % 4 or not vram <= target < vram + 4 * len(words):
                break
            targets.append(target)
        if len(targets) >= bound:
            return targets
    return None


def _reach(code, start, vram, order, cpu, edges):
    """The word index just past everything that runs from word `start`, or None when some of it can't be followed."""
    at = 4 * start
    inner = {site - at: [target - at for target in targets] for site, targets in edges.items()
             if site >= at and min(targets) >= at}
    if len(inner) > MAX_TABLES:
        return None
    flow = extent(code, at, len(code), vram + at, order, cpu, max_steps=len(code) // 4 + 8, resolved_indirect=inner)
    return start + flow['extent_bytes'] // 4 if flow['flow_bounded'] else None


def _clean(words, vram, at, stop):
    """Whether the straight line from words[at] reads as the start of a compiled function."""
    line = fixes._straight(words[:stop], at)
    return fixes.contradiction(line, vram + 4 * at, len(line)) is None


def _opens_frame(words, at):
    """Whether a frame opens at words[at], or after a few loads the scheduler put above it."""
    for i in range(at, min(at + fixes.LEAD + 1, len(words))):
        step = fixes._sp_step(words[i])
        if step is not None:
            return step < 0
        ins = rabbitizer.Instruction(words[i])
        if not ins.isValid() or ins.hasDelaySlot() or ins.doesStore():
            return False
    return False


def _kind(words, vram, at, stop):
    if words[at] == JR_RA:
        return 'empty' if words[at + 1] == 0 else 'stub'
    if not _clean(words, vram, at, stop):
        return 'leftover'
    if fixes._frame_shape(words, at, stop):
        return 'function'
    if fixes._late_frame_shape(words, at, stop):
        return 'late'
    return 'leaf' if fixes._leaf_shape(words, at, stop) else 'code'


def pieces(code, vram, *, big_endian=True, cpu='', read=None):
    """The `Piece`s of a function's words, its own flow (`body`) first, or [] when there is nothing but the body or
    its flow can't be followed. `read(address, size)`: the image's bytes for its switch tables, or None."""
    order = 'big' if big_endian else 'little'
    code = code[:len(code) & ~3]
    words = fixes._words(code, big_endian)
    count = len(words)
    if count < 4:
        return []
    edges = {}
    at = _reach(code, 0, vram, order, cpu, edges)
    if at is None and read is not None and any(w & 0xFC1FFFFF == 8 and w != JR_RA for w in words):
        edges = _tables(code, vram, order, read)
        at = _reach(code, 0, vram, order, cpu, edges) if edges else None
    if at is None or at >= count:
        return []
    found = [Piece(0, at, 'body')]
    frame = next((-s for w in words[:at] if (s := fixes._sp_step(w)) is not None and s < 0), 0)
    if frame:
        stop = fixes._closed(words, vram, at)
        tail = words[at:stop]
        if tail[-2:-1] == [JR_RA] and [s for w in tail if (s := fixes._sp_step(w)) is not None] == [frame]:
            found.append(Piece(at, stop, 'epilogue'))
            at = stop
    while at < count:
        start = at
        if words[at] == 0:
            while at < count and words[at] == 0:
                at += 1
            found.append(Piece(start, at, 'zeros'))
            continue
        stop = _reach(code, at, vram, order, cpu, edges)
        kind = _kind(words, vram, at, stop) if stop is not None else 'leftover'
        if kind == 'leftover':
            for k in range(1, min(fixes.MAX_WORDS, count - at - 2) + 1):
                end = _reach(code, at + k, vram, order, cpu, edges)
                if (end is not None and fixes._frame_shape(words, at + k, end) and _clean(words, vram, at + k, end)
                        and (why := fixes.contradiction(words[at:], vram + 4 * at, k)) and why.hard):
                    found.append(Piece(at, at + k, 'stray'))
                    at += k
                    break
            if at != start:
                continue
            if _opens_frame(words, at) and _clean(words, vram, at, count):
                found.append(Piece(at, count, 'start'))
            else:
                found.append(Piece(at, count, 'leftover'))
            break
        found.append(Piece(at, stop, kind))
        at = stop
    return found if any(p.kind not in ('body', 'epilogue') for p in found) else []


def own_end(found):
    """The word index where the function itself ends: its body, and the dead epilogue right after it."""
    return found[1].end if len(found) > 1 and found[1].kind == 'epilogue' else found[0].end


def certain(found, words, vram, callers=()):
    """Whether the piece right after the function is another function beyond doubt (module docstring). A two-word
    body that only jumps to itself stays with review: it may be a stub to drop (entry_fixes._self_loop_stub)."""
    end = own_end(found)
    after = next((p for p in found if p.start == end), None)
    if after is None or end <= 2 or not (after.kind == 'function' or callers and after.kind in ('late', 'leaf')):
        return False
    return fixes._handwritten(words[:after.end], vram) is None


# ---- the start

def early_start(words, vram):
    """How many leading words are not this function's (1 to 3) and why, or None. The caller checks that the code
    before returned and that nothing enters them."""
    for k in range(1, min(fixes.MAX_WORDS, len(words) - 2) + 1):
        if rabbitizer.Instruction(words[k - 1]).hasDelaySlot():
            return None
        half = next((w for w in words[:k] if (w >> 26) in UNALIGNED_HALF and not any(
            v >> 26 == UNALIGNED_HALF[w >> 26] and v >> 21 & 31 == w >> 21 & 31 for v in words)), None)
        if half is None:
            continue
        stop = fixes._closed(words, vram, k)
        if ((fixes._frame_shape(words, k, stop) or fixes._leaf_shape(words, k, stop))
                and _clean(words, vram, k, stop)):
            name = rabbitizer.Instruction(half).getOpcodeName()
            return k, (f'`{name}` is half of an unaligned doubleword access and its other half is nowhere in the '
                       'function, which no compiler writes')
    return None


def _condition(word):
    """'sets' for `c.cond.fmt`, 'reads' for `bc1f`/`bc1t` and their likely forms, else None."""
    if word >> 26 != 0x11:
        return None
    fmt = word >> 21 & 31
    if fmt == 8:
        return 'reads'
    return 'sets' if fmt in (16, 17) and word & 0x30 == 0x30 else None


def _undefined(words, vram):
    """Why the straight line from words[0] reads state no caller sets, or None."""
    line = fixes._straight(words, 0)
    for word in line:
        what = _condition(word)
        if what == 'sets':
            break
        if what == 'reads':
            return 'branches on a floating-point condition nothing in it sets'
    return fixes.contradiction(line, vram, len(line))


def late_start(words, vram, before):
    """How many of the words just before the entry are its first ones, and why, or None. `before`: those words, the
    nearest last, all outside any function's own flow (the caller's to know)."""
    if not any((s := fixes._sp_step(w)) is not None and s < 0 for w in words[:fixes.LEAD]) or not (
            why := _undefined(words, vram)):
        return None
    for k in range(1, min(MAX_LEAD, len(before)) + 1):
        word = before[-k]
        ins = rabbitizer.Instruction(word)
        if (not ins.isValid() or ins.hasDelaySlot() or ins.doesStore() or fixes._sp_step(word) is not None
                or fixes._try(ins.isTrap)):
            return None
        if word and _undefined([*before[-k:], *words], vram - 4 * k) is None:
            return k, why
    return None


# ---- one project

def _reader(net, proj, fn):
    """The bytes the function's own overlay holds at an address: the judge's reader, then what is loaded with the
    code at its ROM offset (`own_image`). A table is taken only when every entry lands inside the function."""
    made = []

    def read(address, size):
        if not made:
            try:
                made.append(net.reader(proj, fn))
            except Exception:  # noqa: BLE001 - a project without its ROM: no table, so no pieces
                made.append(lambda address, size: None)
        try:
            data = made[0](address, size)
        except Exception:  # noqa: BLE001 - several overlays at this address: not known
            return None
        own = getattr(made[0], 'own_image', None)
        return own(address, size) if data is None and own is not None else data
    return read


def of(net, proj, fn):
    return pieces(fn['target'] or b'', fn['vram'], big_endian=bool(proj['big_endian']),
                  cpu=net.console(proj).cpu_variant, read=_reader(net, proj, fn))


def add_fixes(net, proj, live, relocs, found, check=lambda: None):
    """Add the certain splits to `entry_fixes`' findings (`found`, {name: Fix}), for functions it said nothing about.
    After its Rust and Python forms alike, as boundary_repairs._known_entries is. `live`: the current functions' rows;
    `relocs`: {id: their relocations as JSON}."""
    todo = [row for row in live if row['status'] != 'matched' and row['name'] not in found and len(row['target']) >= 16]
    pointed = None
    for row in todo:
        check()
        got = of(net, proj, row)
        if not got:
            continue
        words = fixes._words(row['target'], bool(proj['big_endian']))
        end = own_end(got)
        at = row['vram'] + 4 * end
        if pointed is None:
            pointed = _pointed(live, relocs)
        # An address several entries cover (overlays loaded at one place) says nothing about whose pointer it is.
        callers = sorted(pointed.get(at, set()) - {row['name']})
        if callers and sum(r['vram'] <= at < r['vram'] + r['size'] for r in live) > 1:
            callers = []
        if not certain(got, words, row['vram'], callers):
            continue
        after = next(p for p in got if p.start == end)
        evidence = [f'Every branch, jump and switch of {row["name"]} stays before 0x{at:08X}, where its code '
                    f'{_ends(words, end)}; nothing in it reaches the words after that.',
                    f'0x{at:08X} {_SAYS[after.kind]}.']
        if callers:
            evidence.append(f'{", ".join(callers[:3])} point{"s" if len(callers) == 1 else ""} at 0x{at:08X}.')
        found[row['name']] = fixes.Fix(row['name'], row['vram'], 'split_end', at, 'auto', evidence)


def _pointed(live, relocs):
    out = {}
    for row in live:
        for _, kind, address in json.loads(relocs.get(row['id']) or '[]'):
            if kind in fixes.POINTER_RELOCS:
                out.setdefault(address, set()).add(row['name'])
    return out


_SAYS = {'function': 'opens a stack frame of its own and gives it back before it returns',
         'late': 'opens a stack frame of its own after a few loads, and gives it back before it returns',
         'leaf': 'is a complete function without a stack frame, ending on its return',
         'stub': 'is a function that only returns a value',
         'empty': 'is an empty function (`jr $ra; nop`)',
         'start': 'opens a stack frame of its own (its end could not be followed)',
         'code': 'is code of its own that closes without reaching back'}


def _ends(words, end):
    return 'returns' if words[end - 2] == JR_RA else 'ends in a loop or jump that never comes back'


def steps(name, vram, found):
    """[(function, action, end, entry or None)] that leave one function per extent: each made on the function the
    one before created."""
    out = []
    owner, end = name, own_end(found)
    for piece in found:
        if piece.start < end or piece.kind not in SEPARATE:
            continue
        at = vram + 4 * piece.start
        out.append((owner, 'split_end', at, None) if piece.start == end else (owner, 'split_gap', vram + 4 * end, at))
        owner, end = f'func_{at:08X}', piece.end
    if end < found[-1].end:
        out.append((owner, 'adjust', vram + 4 * end, None))
    return out


def _step_text(step):
    owner, action, end, entry = step
    where = f'end="0x{end:08X}"' + (f', entry="0x{entry:08X}"' if entry is not None else '')
    return f'propose_change(function="{owner}", action="{action}", {where}, evidence=...)'


def describe(name, vram, code, found, *, big_endian=True, ido=False, stored=lambda address: False):
    """The finding as [(address, sentence)], the diagnosis first and the changes to propose last, or []."""
    if not found:
        return []
    words = fixes._words(code, big_endian)
    end = own_end(found)
    others = [p for p in found if p.kind in SEPARATE]
    rest = [p for p in found if p.kind in ('leftover', 'stray')]
    if others and not rest and all(p.kind == 'empty' for p in others):
        at = vram + 4 * others[0].start
        what = (f'IDO writes one after a body whose last statement is `return`, so it is usually {name}\'s own: write the '
                'C first, and when only that pair is missing split it off' if ido else
                'It is most likely an empty function of its own (`void f(void) {}`). Split it off')
        return [(at, f'Nothing in {name} reaches the `jr $ra; nop` at 0x{at:08X}. {what}: split_function(at="{at:#x}").')]
    if not others and not rest:
        return []
    first = vram + 4 * end
    count = len(others)
    tail = found[-1].end - end
    lead = (f'This extent holds {count + 1} functions' if count else
            f'The last {tail} words of this extent are' if tail > 1 else 'The last word of this extent is') + (
            '' if count else ' not this function\'s')
    out = [(first, f'{lead}: every branch, jump and switch of {name} stays before 0x{first:08X}, where its code '
                   f'{_ends(words, end)}, and nothing in it reaches what follows.')]
    for piece in [p for p in found if p.kind in SEPARATE or p.kind in ('leftover', 'stray')][:MAX_LISTED]:
        at = vram + 4 * piece.start
        size = piece.end - piece.start
        if piece.kind in ('leftover', 'stray'):
            # (a return inside: real code is in there, after stray words or with a switch that can't be followed)
            what = ('holds code, but does not read as a function from its first word: look for where the next one starts'
                    if JR_RA in words[piece.start:piece.end - 1] else
                    'does not read as code: data, padding, or leftovers')
            out.append((at, f'0x{at:08X} ({size} word{"s" if size != 1 else ""}) {what}.'))
        else:
            pointer = ' A word of the image holds this address.' if stored(at) else ''
            out.append((at, f'0x{at:08X} ({size} instructions) {_SAYS[piece.kind]}.{pointer}'))
    change = [_step_text(step) for step in steps(name, vram, found)[:MAX_LISTED]]
    out.append((first, 'No C for this extent can match until it is cut. Propose, in this order (each cut starts the '
                       'function the next one names; apply=true once you have checked the listing): ' + '; '.join(change) + '.'))
    return out


def _stored(image, order):
    def held(address):
        needle, at = address.to_bytes(4, order), -1
        while (at := image.find(needle, at + 1)) >= 0:
            if at % 4 == 0:
                return True
        return False
    return held


def start_notes(net, proj, fn, words):
    """[(address, sentence)] when the function seems to start a few words late or early."""
    order = 'big' if proj['big_endian'] else 'little'
    image, segments = net._rom(proj)
    rom, vram = fn['rom_offset'], fn['vram']
    owner = [s for s in segments if s.rom_start <= rom < s.rom_end and s.vram + rom - s.rom_start == vram]
    if len(owner) != 1:
        return []
    low = max(owner[0].rom_start, rom - 4 * (MAX_LEAD + 2))
    before = [int.from_bytes(image[at:at + 4], order) for at in range(low, rom, 4)]
    if len(before) < 2:
        return []
    late, early = late_start(words, vram, before), early_start(words, vram)
    if not late and not early:
        return []
    refs = net.xrefs(proj)

    def entered(address):
        return bool(refs['used_by'].get(address, set()) - {vram} or refs['called_by'].get(address))
    if early and any(fixes._unconditional(w) for w in before[-3:-1]) and not any(
            entered(vram + 4 * i) for i in range(early[0])):
        k, why = early
        at = vram + 4 * k
        return [(vram, f'The first {k} word{"s" if k != 1 else ""} of this extent {"are" if k != 1 else "is"} not its '
                       f'code: {why}. The code before returned and nothing enters them; 0x{at:08X} reads as a whole '
                       f'function. Propose: propose_change(function="{fn["name"]}", action="trim_start", '
                       f'end="0x{at:08X}", evidence=...).')]
    if late and not entered(vram) and _outside_flow(net, proj, fn, late[0]):
        k, why = late
        at = vram - 4 * k
        return [(vram, f'This function probably starts {k} word{"s" if k != 1 else ""} too late: its first block {why}, and the words '
                       f'before it, from 0x{at:08X}, set exactly that and belong to no function\'s flow (the scheduler '
                       f'moved them above the frame). Propose: propose_change(function="{fn["name"]}", '
                       f'action="extend_start", entry="0x{at:08X}", evidence=...).')]
    return []


def _outside_flow(net, proj, fn, k):
    """Whether the `k` words before `fn` are no other function's running code: no live entry holds them, or the one
    that does ends before them, or has no return or jump at all (a run of data read as code)."""
    low = fn['vram'] - 4 * k
    rows = net.project_store(proj['id']).all(
        'SELECT name,vram,rom_offset,size,target,status FROM functions WHERE project_id=? AND gone_mark IS NULL AND id!=? '
        'AND rom_offset<? AND rom_offset+size>?', proj['id'], fn['id'], fn['rom_offset'], fn['rom_offset'] - 4 * k)
    for row in rows:
        if row['status'] == 'matched' or row['vram'] >= low:
            return False
        got = of(net, proj, row)
        if got:
            if row['vram'] + 4 * own_end(got) > low:
                return False
        elif any(fixes._unconditional(w) for w in fixes._words(row['target'], bool(proj['big_endian']))):
            return False
    return True


def notes(net, proj, fn):
    """Everything this module says about one function, [(address, sentence)], or []. Never raises: it is a hint."""
    fn = dict(fn)
    if (proj['arch'] != 'mips' or fn.get('status') == 'matched' or fn.get('gone_mark') is not None or not net.is_rom(proj)
            or not fn.get('target') or fn.get('vram') is None or fn.get('rom_offset') is None):
        return []
    try:
        big = bool(proj['big_endian'])
        words = fixes._words(fn['target'], big)
        from ..project import compiler_for
        ido = str((compiler_for(net.cfg(proj), fn['vram'], fn) or {}).get('toolchain', '')).startswith('ido')
        image = net._rom(proj)[0]
        return [*start_notes(net, proj, fn, words),
                *describe(fn['name'], fn['vram'], fn['target'], of(net, proj, fn), big_endian=big, ido=ido,
                          stored=_stored(image, 'big' if big else 'little'))]
    except Exception:  # noqa: BLE001 - a project without its image or segments has no evidence to add
        return []


def brief(net, proj, fn):
    """The lines agents read before they work on a function whose extent is not one function, or None."""
    found = notes(net, proj, fn)
    return 'Boundary: ' + ' '.join(text for _, text in found) if found else None
