"""Functions an import cut into pieces, put back together by following their own code.

The rules before this one compare two neighbours: "this piece runs on into the next". Read that way a function cut in
three or more is only half repaired, or joined at the wrong place. One N64 game's project (imported before the
importer could follow these) had a worker loop whose three pieces were to be joined two and one, a copy loop entered in
the middle (`j` over its first two instructions, so the piece before them "ended" on that jump and was left out), a
switch cut at each of its cases, and entries of a single word: the linker filled the gap before them with leftover
words, the last of which reads as a jump, and a jump's delay slot was taken to be the next function's first instruction.

`whole` starts at a function's first word, follows every branch, jump and proven switch table, and says where the code
ends, over as many pieces as it takes. Joined only when all of this holds:
  - something enters the first word (a call, a pointer), or it opens a stack frame after code that returned;
  - the flow is fully known and stays between there and the next independent entry;
  - every piece inside it lies wholly inside, isn't matched, and is entered from nowhere else;
  - it opens at most one frame, and gives back what it took wherever it returns.
Compiled or not makes no difference: where a routine ends is the same question, and its pieces' verdicts ("no C makes
this fragment") were about pieces that are no functions. A person's decision and verified library code are never
overruled: those are suggestions.

`filler` is the other half: at most three words between a return and the next aligned entry (or the end of the code)
that nothing enters, zeros and leftovers mixed (`nop` then 0x000F5A4F). Zeros alone and a single leftover word had
rules; a run of both had none. Words that hold a return are never filler: `jr $ra; nop` is an empty function, and four
in five of the two-word runs this found at first were just that. `glued` finds such words at the front of an entry whose
own code goes on in the next piece, `trailing` finds them at the end of one. `fronted` finds them by what they do to
the verdict: a constructor behind such words ("S3ST", "cdtr") "read $t2 before setting it" and was set aside as
hand-written, sixteen of them in one N64 game, though each compiled to the byte from its real, aligned entry.

MIPS ROM projects, as every boundary repair here is (boundary_repairs._supported).
"""
import json
from bisect import bisect_left

from . import entry_fixes as fixes
from .extent_entries import _opens_frame, _reach, _tables

MAX_WINDOW = 0x4000  # bytes followed past the first word: a longer function cut in pieces is left for review
FILL_BYTES = 12  # 16-byte alignment leaves at most three words


class Layout:
    """The project's live entries and everything in the image that enters an address."""

    def __init__(self, live, relocs, image, segments, big_endian, cpu='', stored=lambda word: False):
        """`stored(word)`: whether an aligned word of the image has this value."""
        self.cpu, self.stored = cpu, stored
        self.order = 'big' if big_endian else 'little'
        self.image, self.segments, self.big_endian = image, segments, big_endian
        self.live = sorted((r for r in live if r['rom_offset'] is not None), key=lambda r: (r['rom_offset'], r['size']))
        self.starts = [r['rom_offset'] for r in self.live]
        self.into = {}  # address -> [(address of the instruction, 'call' | 'jump' | 'pointer')]
        for row in self.live:
            for i, word in enumerate(fixes._words(row['target'], big_endian)):
                at = row['vram'] + 4 * i
                target = fixes._target(word, at)
                if target is not None:
                    self.into.setdefault(target, []).append((at, 'call' if fixes._calls(word) else 'jump'))
            for offset, kind, address in json.loads(relocs.get(row['id']) or '[]'):
                if kind in (2, 5, 6):  # an address built or stored (a 26-bit jump is read from its word above)
                    self.into.setdefault(address, []).append((row['vram'] + offset, 'pointer'))

    def word(self, rom):
        return int.from_bytes(self.image[rom:rom + 4], self.order)

    def segment(self, row):
        owners = [s for s in self.segments if s.rom_start <= row['rom_offset'] < s.rom_end
                  and s.vram + row['rom_offset'] - s.rom_start == row['vram']]
        return owners[0] if len(owners) == 1 else None

    def entered(self, lo, hi, inside_lo, inside_hi):
        """Whether anything enters [lo, hi) other than a branch or jump from [inside_lo, inside_hi)."""
        return any(kind != 'jump' or not inside_lo <= at < inside_hi
                   for address in range(lo, hi, 4) for at, kind in self.into.get(address, ()))

    def called(self, address, lo, hi):
        """Whether code outside [lo, hi) calls or points at `address`."""
        return any(kind != 'jump' and not lo <= at < hi for at, kind in self.into.get(address, ()))

    def returned_before(self, row, segment):
        """Whether the code before `row` ended on a transfer, up to FILL_BYTES of filler back."""
        for gap in range(0, FILL_BYTES + 4, 4):
            at = row['rom_offset'] - gap - 8
            if at >= segment.rom_start and self.word(at) == fixes.JR_RA:
                return True
        return False


def _balanced(words):
    """One frame at most, opened before anything returns and given back exactly wherever the code pops it."""
    steps = [s for w in words if (s := fixes._sp_step(w)) is not None]
    opened = [s for s in steps if s < 0]
    if len(opened) > 1:
        return False
    pops = {s for s in steps if s > 0}
    return pops <= {-opened[0]} if opened else not pops


def whole(layout, row, read):
    """(end address, the pieces after `row` that are the rest of it), or None when `row` is all there is or some of
    its flow can't be followed. No pieces: the rest of it is in no entry at all (a function reached only by pointer
    behind a stray word, of which the import kept the first instruction). `read(address, size)`: the image's bytes for its switch tables."""
    segment = layout.segment(row)
    if segment is None or not row['size']:
        return None
    rom, vram, end = row['rom_offset'], row['vram'], row['vram'] + row['size']
    limit = min(segment.rom_end, rom + MAX_WINDOW)
    index = bisect_left(layout.starts, rom)
    after = []
    for other in layout.live[index:]:
        if other is row or other['rom_offset'] < rom or other['rom_offset'] == rom:
            if other is not row and other['rom_offset'] == rom:
                return None  # two entries start here: which one is the function is not known
            continue
        if other['rom_offset'] >= limit:
            break
        address = vram + other['rom_offset'] - rom
        if (other['status'] == 'matched' or other['vram'] != address
                or layout.called(address, vram, address)):
            limit = other['rom_offset']  # an entry of its own: this function ends before it
            break
        after.append(other)
    if limit - rom < 8:
        return None
    code = layout.image[rom:limit]
    words = fixes._words(code, layout.big_endian)
    edges = {}
    stop = _reach(code, 0, vram, layout.order, layout.cpu, edges)
    if stop is None and any(w & 0xFC1FFFFF == 8 and w != fixes.JR_RA for w in words):
        edges = _tables(code, vram, layout.order, read)
        stop = _reach(code, 0, vram, layout.order, layout.cpu, edges) if edges else None
    if stop is None:
        return None
    finish = vram + 4 * stop
    pieces = [other for other in after if other['vram'] < finish]
    if finish <= end or any(other['vram'] + other['size'] > finish for other in pieces):
        return None
    if not pieces and (stop < 4 or words[stop - 2] != fixes.JR_RA or (step := fixes._sp_step(words[0])) is None or step >= 0):
        return None  # words nothing holds are its rest only when they close the frame it opened with a return
    if layout.entered(vram + 4, finish, vram, finish) or not _balanced(words[:stop]):
        return None
    cases = {vram + target for targets in edges.values() for target in targets}
    if any(layout.stored(0x0C000000 | piece['vram'] >> 2 & 0x3FFFFFF)
           or piece['vram'] not in cases and layout.stored(piece['vram']) for piece in pieces):
        return None  # a call from code no entry holds, or a pointer in a table that isn't this function's switch
    opens = (step := fixes._sp_step(words[0])) is not None and step < 0
    if not (layout.called(vram, vram, finish) or opens and layout.returned_before(row, segment)):
        return None
    return finish, pieces


def dead_epilogue(layout, row, after):
    """Why `after` is the epilogue of `row`, a function that never returns, or None.

    GCC still writes the epilogue after an endless loop. Nothing reaches it, so following the code stops at the loop's
    jump and the split made it a function of its own (libultra's thread loops, filed as assembly while the loop's C
    scored the eight missing rows for days). It is this function's when it only restores what that one saved, from the
    same slots, returns and gives the same frame back."""
    segment = layout.segment(row)
    end = row['vram'] + row['size']
    if (segment is None or layout.segment(after) != segment or after['vram'] != end
            or after['rom_offset'] != row['rom_offset'] + row['size'] or after['status'] == 'matched'):
        return None
    first, rest = fixes._words(row['target'], layout.big_endian), fixes._words(after['target'], layout.big_endian)
    if len(first) < 3 or len(rest) < 2 or fixes.JR_RA in first or rest[-2] != fixes.JR_RA:
        return None
    frame = fixes._sp_step(first[0])
    loop = fixes._target(first[-2], end - 8)
    if (frame is None or frame >= 0 or not fixes._unconditional(first[-2]) or loop is None
            or not row['vram'] <= loop < end or rest[-1] != 0x27BD0000 | -frame & 0xFFFF):
        return None
    kept = (*range(16, 24), 30, 31)

    def moved(words, whole, double):
        return {(w >> 26 == double, w >> 16 & 31, w & 0xFFFF) for w in words if w >> 21 & 31 == 29
                and (w >> 26 == whole and w >> 16 & 31 in kept or w >> 26 == double and w >> 16 & 31 >= 20)}
    saved, restored = moved(first, 43, 61), moved(rest[:-2], 35, 53)  # sw / sdc1, lw / ldc1
    if saved != restored or len(restored) != len(rest) - 2 or not restored:
        return None
    if layout.entered(end, end + after['size'], 0, 0) or any(
            layout.stored(address) or layout.stored(0x0C000000 | address >> 2 & 0x3FFFFFF)
            for address in range(end, end + after['size'], 4)):
        return None
    return [f'{row["name"]} never returns (it ends on a jump back into itself), and these words only restore the '
            f'registers it saved, return and give back its {-frame}-byte frame: its epilogue.',
            'Nothing branches to, calls or points at them.']


def orphan_saves(layout, row):
    """(the real start, why) when the words that save $a0-$a3 for a variadic function sit just before `row`, in no
    function, or None.

    GCC 2.x stores a `...` function's argument registers in the caller's home area before it opens its own frame. A
    split that started at the `addiu $sp` left those stores outside every function, and each draft of it missed them
    (an assert printer stayed at the same score under every compiler)."""
    segment = layout.segment(row)
    rom, vram = row['rom_offset'], row['vram']
    words = fixes._words(row['target'], layout.big_endian)
    if segment is None or not words or (step := fixes._sp_step(words[0])) is None or step >= 0:
        return None
    count, register = 0, 7
    while register >= 4 and rom - 4 * (count + 1) >= segment.rom_start and (
            layout.word(rom - 4 * (count + 1)) == 0xAFA00000 | register << 16 | 4 * (register - 4)):
        count, register = count + 1, register - 1
    if not count:
        return None
    start, entry = rom - 4 * count, vram - 4 * count
    index = bisect_left(layout.starts, rom)
    if any(other['rom_offset'] + other['size'] > start for other in layout.live[max(0, index - 4):index]):
        return None
    if not any(start - gap - 8 >= segment.rom_start and layout.word(start - gap - 8) == fixes.JR_RA
               for gap in range(0, FILL_BYTES + 4, 4)):
        return None
    # the body takes the address of the home area (va_start)
    if not any(w >> 21 == (9 << 5 | 29) and w >> 16 & 31 != 29 and -step <= w & 0xFFFF <= 16 - step for w in words):
        return None
    if layout.called(vram, vram, vram + row['size']):
        return None  # something calls it where it starts now
    return entry, [f'The {count} word{"s" if count > 1 else ""} before 0x{vram:08X} store{"" if count > 1 else "s"} the '
                   'argument registers where a variadic function keeps them, and no function holds them.',
                   'This one takes the address of that area, so its code starts there.']


def filler(layout, row):
    """Why the whole of `row` is alignment between two functions, or None."""
    segment = layout.segment(row)
    if segment is None or not 0 < row['size'] <= FILL_BYTES:
        return None
    rom, vram = row['rom_offset'], row['vram']
    index = bisect_left(layout.starts, rom)
    following = next((r for r in layout.live[index:] if r['rom_offset'] >= rom + row['size']), None)
    start = next((at + 8 for at in range(rom - 8, max(segment.rom_start, rom - FILL_BYTES - 4) - 1, -4)
                  if layout.word(at) == fixes.JR_RA), None)
    if start is None:
        return None
    last = rom + row['size'] == segment.rom_end
    finish = segment.rom_end if last else following['rom_offset'] if following is not None else 0
    lo, hi = vram - (rom - start), vram + finish - rom
    if not start <= rom < finish <= start + FILL_BYTES:
        return None
    if any(layout.word(at) & 0xFC1FFFFF == 8 for at in range(start, finish, 4)):
        return None  # a return: an empty function, or the end of one
    if any(layout.word(at) >> 24 == 0x80 for at in range(start, finish, 4)):
        return None  # an address in RAM: a table's words, not leftovers
    if not last:
        step = fixes._sp_step(layout.word(finish))
        if (following['vram'] != hi or hi % 8
                or not (step is not None and step < 0 or layout.called(hi, lo, hi))):
            return None
    if layout.entered(lo, hi, lo, hi) or any(
            layout.stored(address) or layout.stored(0x0C000000 | address >> 2 & 0x3FFFFFF) for address in range(lo, hi, 4)):
        return None
    after = 'the segment\'s code ends' if last else f'{following["name"]} starts, aligned,'
    return [f'The function before returns at 0x{lo - 8:08X} and {after} at 0x{hi:08X}; the {(hi - lo) // 4} '
            f'word{"s" if hi - lo > 4 else ""} between hold no return and are zeros or leftovers of the linker.',
            'Nothing branches to, calls or points at them.']


def glued(layout, row, read):
    """(the real entry's address, why) when `row` starts with leftover words the last of which reads as a jump or
    branch, or None. Its "delay slot" is then a function's first instruction, so the split kept both together, and
    often ended the piece there. Compiled code never branches out of its own function, nor opens a frame in the delay
    slot of a jump it leaves by."""
    segment = layout.segment(row)
    words = fixes._words(row['target'], layout.big_endian)
    rom, vram = row['rom_offset'], row['vram']
    if segment is None or rom - 8 < segment.rom_start or layout.word(rom - 8) != fixes.JR_RA:
        return None
    for k in range(1, min(FILL_BYTES // 4 + 1, len(words))):
        entry, word = vram + 4 * k, words[k - 1]
        if word & 0xFC1FFFFF == 8 or layout.called(entry - 4, entry - 4, entry):
            return None
        target = fixes._target(word, entry - 4)
        if entry % 8 or target is None or fixes._calls(word) or not _opens_frame(words, k):
            continue
        if layout.entered(vram, entry, vram, entry):
            return None
        rest = {**row, 'rom_offset': rom + 4 * k, 'vram': entry, 'size': row['size'] - 4 * k, 'target': row['target'][4 * k:]}
        got = whole(layout, rest, read)
        if got:
            finish = got[0]
        else:
            stop = _reach(rest['target'], 0, entry, layout.order, layout.cpu, {})
            if stop is None or not _balanced(words[k:k + stop]) or (
                    4 * stop != rest['size'] and not trailing(layout, rest, read)):
                continue
            finish = entry + 4 * stop
        if vram <= target < finish and target != entry:  # (a branch to its own delay slot is no compiler's either)
            continue
        return entry, [f'The code before 0x{vram:08X} returns, and nothing enters the {k} word{"s" if k > 1 else ""} '
                       f'before 0x{entry:08X}.',
                       f'0x{entry:08X} opens a stack frame that its code gives back by 0x{finish:08X}; the word before it '
                       'only reads as a jump (to nowhere in this function), which made this its delay slot.']
    return None


def fronted(layout, row, read, asm_reason):
    """(the real entry's address, why) when `row` is taken for hand-written only because of the leftover words before
    its 16-byte aligned entry, or None. `asm_reason(code)`: the console's reason no compiler made this code."""
    segment = layout.segment(row)
    rom, vram = row['rom_offset'], row['vram']
    skip = -vram % 16  # an object's code starts on a 16-byte boundary, so the gap ends on the next one
    entry = vram + skip
    if (segment is None or not 0 < skip < row['size'] or rom - 8 < segment.rom_start
            or layout.word(rom - 8) != fixes.JR_RA):
        return None
    words = fixes._words(row['target'], layout.big_endian)
    k = skip // 4
    # the entry is known to other code; the words before it are entered by nothing and hold no return
    if (not (layout.called(entry, vram, vram + row['size']) or layout.stored(entry)
             or layout.stored(0x0C000000 | entry >> 2 & 0x3FFFFFF))
            or layout.entered(vram, entry, vram, entry)
            or any(w & 0xFC1FFFFF == 8 for w in words[:k])
            or any(layout.stored(at) or layout.stored(0x0C000000 | at >> 2 & 0x3FFFFFF) for at in range(vram, entry, 4))):
        return None
    before = asm_reason(row['target'])
    if not before or asm_reason(row['target'][skip:]):
        return None
    rest = {**row, 'rom_offset': rom + skip, 'vram': entry, 'size': row['size'] - skip, 'target': row['target'][skip:]}
    stop = _reach(rest['target'], 0, entry, layout.order, layout.cpu, {})
    if stop is None or not _balanced(words[k:k + stop]) or 4 * stop != rest['size'] and not trailing(layout, rest, read):
        return None
    return entry, [f'The code before 0x{vram:08X} returns, and nothing enters the {k} word{"s" if k > 1 else ""} '
                   f'before 0x{entry:08X}, a 16-byte boundary that other code calls or points at.',
                   f'Only with those words does it look hand-written ({before.rstrip(".")}); from 0x{entry:08X} it reads as '
                   'compiled code.']


def trailing(layout, row, read):
    """(where the function really ends, why) when its last one to three words are leftovers, or None."""
    code = row['target']
    words = fixes._words(code, layout.big_endian)
    edges = {}
    stop = _reach(code, 0, row['vram'], layout.order, layout.cpu, edges)
    if stop is None and any(w & 0xFC1FFFFF == 8 and w != fixes.JR_RA for w in words):
        edges = _tables(code, row['vram'], layout.order, read)
        stop = _reach(code, 0, row['vram'], layout.order, layout.cpu, edges) if edges else None
    if stop is None or not 0 < len(words) - stop <= FILL_BYTES // 4 or stop < 3 or words[stop - 2] != fixes.JR_RA:
        return None
    if not _balanced(words[:stop]):
        return None
    rest = {**row, 'rom_offset': row['rom_offset'] + 4 * stop, 'vram': row['vram'] + 4 * stop, 'size': 4 * (len(words) - stop)}
    why = filler(layout, rest)
    return (rest['vram'], why) if why else None


def add_fixes(net, proj, live, relocs, found, image, segments, stored=frozenset(), check=lambda: None):
    """Add the joins and filler to `found` ({name: Fix}). A join replaces what the pairwise rules said of its pieces:
    they saw only part of the function. `live`: the current functions' rows; `relocs`: {id: relocations as JSON};
    `stored`: the image's aligned words (boundary_repairs._Stored)."""
    from .boundary_repairs import _decided
    from .extent_entries import _reader
    layout = Layout(live, relocs, image, segments, bool(proj['big_endian']), net.console(proj).cpu_variant, stored.__contains__)
    metas, asm_reason = {}, net.console(proj).asm_reason

    def decided(row):
        if row['id'] not in metas:
            metas[row['id']] = _decided(json.loads(row['meta'] or '{}'))
        return metas[row['id']]
    taken = set()
    for row in layout.live:
        check()
        if row['status'] == 'matched' or row['name'] in taken:
            continue
        got = whole(layout, row, _reader(net, proj, row))
        if not got:
            continue
        finish, pieces = got
        names = [piece['name'] for piece in pieces]
        said = found.get(names[0]) if names else None
        if len(names) == 1 and said and (said.kind, said.at, said.confidence) == ('join_previous', row['vram'], 'auto'):
            continue  # the rule for two neighbours says the same
        taken.update(names)
        for name in names:
            found.pop(name, None)
        held = [piece['name'] for piece in (row, *pieces) if decided(piece)]
        asm = fixes._handwritten(fixes._words(image[row['rom_offset']:row['rom_offset'] + finish - row['vram']],
                                              layout.big_endian), row['vram'])
        through = f'through {", ".join(names)} and' if names else 'into words no function holds and'
        inside = ('those pieces' if len(names) > 1 else names[0]) if names else 'the words after it'
        found[row['name']] = fixes.Fix(row['name'], row['vram'], 'adjust', finish, 'suggest' if held else 'auto', [
            f'Its branches, jumps and switches lead {through} end at 0x{finish:08X}.',
            f'Nothing outside 0x{row["vram"]:08X}-0x{finish:08X} enters {inside}.',
            *([f'(`{asm}`: hand-written or library code, whose extent is this all the same.)'] if asm else [])],
            f'{", ".join(held)}: a decision on it is a person\'s.' if held else '')
    for row, after in zip(layout.live, layout.live[1:]):
        check()
        if row['status'] == 'matched' or row['name'] in taken or after['name'] in taken:
            continue
        if why := dead_epilogue(layout, row, after):
            held = [piece['name'] for piece in (row, after) if decided(piece)]
            taken.add(after['name'])
            found.pop(row['name'], None)
            found[after['name']] = fixes.Fix(after['name'], after['vram'], 'join_previous', row['vram'],
                                             'suggest' if held else 'auto', why,
                                             f'{", ".join(held)}: a decision on it is a person\'s.' if held else '')
    for row in layout.live:
        check()
        name = row['name']
        if row['status'] == 'matched' or name in taken or name in found and found[name].confidence == 'auto' or decided(row):
            continue
        if got := orphan_saves(layout, row):
            found[name] = fixes.Fix(name, row['vram'], 'extend_start', got[0], 'auto', got[1])
        elif why := filler(layout, row):
            found[name] = fixes.Fix(name, row['vram'], 'padding', row['vram'], 'auto', why)
        elif got := glued(layout, row, _reader(net, proj, row)):
            found[name] = fixes.Fix(name, row['vram'], 'trim_start', got[0], 'auto', got[1])
        elif got := fronted(layout, row, _reader(net, proj, row), asm_reason):
            found[name] = fixes.Fix(name, row['vram'], 'trim_start', got[0], 'auto', got[1])
        elif got := trailing(layout, row, _reader(net, proj, row)):
            found[name] = fixes.Fix(name, row['vram'], 'adjust', got[0], 'auto', got[1])
