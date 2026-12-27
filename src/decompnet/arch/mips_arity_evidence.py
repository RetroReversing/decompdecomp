"""Conservative entry-register evidence for a MIPS o32 callee."""

from . import mips
from .mips_profile_evidence import JR_RA, words_of

SECOND_ARG = 5
THIRD_ARG = 6
SP = 29
FP = 30
MAX_WORDS = 128
_STACK_WIDTH = {0x20: 1, 0x21: 2, 0x23: 4, 0x24: 1, 0x25: 2, 0x27: 4,
                0x28: 1, 0x29: 2, 0x2B: 4, 0x31: 4, 0x35: 8, 0x37: 8,
                0x39: 4, 0x3D: 8, 0x3F: 8}
_STACK_INTEGER_STORES = (0x28, 0x29, 0x2B, 0x3F)
_PARTIAL_LOADS = (0x1A, 0x1B, 0x22, 0x26)  # ldl, ldr, lwl, lwr retain part of rt
_REGISTER_ALU = frozenset((0, 2, 3, 4, 6, 7, *range(0x20, 0x30)))


def _immediate(word):
    return (word & 0x7FFF) - (word & 0x8000)


def _registers(words, fp_homes=None):
    """Reject unknown instructions and access to the caller's frame or its argument homes."""
    # IDO can materialize an address or move an FP value before allocating the frame.
    prologue_at = next((i for i, word in enumerate(words[:4]) if word >> 16 == 0x27BD), None)
    frame = -_immediate(words[prologue_at]) if prologue_at is not None else 0
    if prologue_at and any(word >> 26 not in (9, 15, 0x11) for word in words[:prologue_at]):
        return None
    if prologue_at and any(word >> 26 == 0x11 and (word >> 21) & 31 not in (4, 5, 6)
                           for word in words[:prologue_at]):
        return None
    if frame < 0 or frame % 4:
        return None
    decoded = []
    for index, word in enumerate(words):
        uses = mips._mips_uses(word)
        if uses is None:
            return None
        reads, writes = uses
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        if op in _PARTIAL_LOADS:
            reads = reads | {rt}
        offset = _immediate(word)
        if FP in reads | writes:
            return None
        if SP in writes:
            prologue = index == prologue_at and word >> 16 == 0x27BD
            in_return_slot = index > 0 and words[index - 1] == JR_RA
            before_return = index + 2 < len(words) and words[index + 1] == JR_RA
            epilogue = (in_return_slot or before_return) and word >> 16 == 0x27BD and offset == frame
            if not (prologue or epilogue):
                return None
        elif SP in reads:
            width = _STACK_WIDTH.get(op)
            first_arg_home = width is not None and frame <= offset and offset + width <= frame + 4
            fp_home = (fp_homes is not None and frame >= 16 and op in (0x31, 0x35, 0x39, 0x3D)
                       and frame <= offset and offset + width <= frame + 16 and offset % width == 0)
            if fp_home:
                mask = ((1 << (width // 4)) - 1) << ((offset - frame) // 4)
                fp_homes[index] = (mask, op in (0x39, 0x3D))
            after_restore = index >= 2 and words[index - 2] >> 16 == 0x27BD and words[index - 1] == JR_RA
            if prologue_at is not None and index < prologue_at:
                return None
            if (after_restore or rs != SP or width is None
                    or not (0 <= offset <= frame - width or first_arg_home or fp_home)
                    or (rt == SP and op in _STACK_INTEGER_STORES)):
                return None
        # Only count immediate ALU writes here. MIPS I loads and coprocessor
        # moves can leave the old argument visible to the next instruction.
        immediate_write = 8 <= op <= 15 or (op == 0 and word & 63 in _REGISTER_ALU)
        decoded.append((reads, writes if immediate_write else set()))
    return decoded


def _branches(words):
    """Decode bounded relative branches. A branch may enter another branch's data-only slot."""
    destinations, delayed = {}, set()
    for index, word in enumerate(words):
        op, rs, rt, funct = word >> 26, (word >> 21) & 31, (word >> 16) & 31, word & 63
        relative = op in (1, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17) or (op == 0x11 and rs == 8)
        if relative:
            target = index + 1 + _immediate(word)
            if not 0 <= target < len(words) or (op == 1 and rt not in (0, 1, 2, 3)):
                return None
            if (words[target] >> 16 == 0x27BD and
                    (_immediate(words[target]) < 0 or target + 1 >= len(words) or words[target + 1] != JR_RA)):
                return None
            destinations[index] = target
        if relative or op == 3 or word == JR_RA:
            delayed.add(index)
        elif op in (2, 0x1D) or (op == 0 and funct in (8, 9, 0x0C)):
            return None
    if any(index + 1 >= len(words) or index + 1 in delayed for index in delayed):
        return None
    return destinations


def _annuls_delay(word):
    op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
    return op in (0x14, 0x15, 0x16, 0x17) or (op == 1 and rt in (2, 3)) or (op == 0x11 and rs == 8 and rt & 2)


def _initialized_fp_homes(words, destinations, fp_homes):
    """Prove that floating loads from argument homes follow stores on every path."""
    pending, seen = [(0, 0)], set()

    def access(index, initialized):
        if index not in fp_homes:
            return initialized
        mask, store = fp_homes[index]
        if store:
            return initialized | mask
        return initialized if initialized & mask == mask else None

    while pending:
        index, initialized = pending.pop()
        if (index, initialized) in seen:
            continue
        seen.add((index, initialized))
        if not 0 <= index < len(words):
            return False
        initialized = access(index, initialized)
        if initialized is None:
            return False
        word = words[index]
        if index in destinations or word >> 26 == 3 or word == JR_RA:
            after_slot = access(index + 1, initialized)
            if after_slot is None:
                return False
            if index in destinations:
                pending.append((destinations[index], after_slot))
                if word >> 26 == 4 and (word >> 21) & 31 == (word >> 16) & 31:
                    continue
                if _annuls_delay(word):
                    after_slot = initialized
            if word != JR_RA:
                pending.append((index + 2, after_slot))
        else:
            pending.append((index + 1, initialized))
    return True


def unused_second_argument(code: bytes, big_endian: bool) -> bool:
    """Whether every path reads a1 only after replacing its incoming value."""
    return unused_argument(code, big_endian, SECOND_ARG)


def unused_argument(code: bytes, big_endian: bool, register: int, *, vram=0, callee_unused=None, allow_fp_homes=False) -> bool:
    """Follow paths that still carry the incoming argument.

    A call may consume it after its delay slot. A caller can supply evidence
    for a directly linked leaf, but we retain liveness after the call because
    the leaf might leave the register untouched on some paths.
    """
    if not code or len(code) % 4 or len(code) > MAX_WORDS * 4:
        return False
    words = words_of(code, big_endian)
    destinations = _branches(words)
    if JR_RA not in words or destinations is None:
        return False
    fp_homes = {} if allow_fp_homes else None
    registers = _registers(words, fp_homes)
    if registers is None or (fp_homes and not _initialized_fp_homes(words, destinations, fp_homes)):
        return False

    pending, seen = [0], set()
    while pending:
        index = pending.pop()
        if not 0 <= index < len(words):
            return False
        if index in seen:
            continue
        seen.add(index)
        reads, writes = registers[index]
        if register in reads:
            return False
        if register in writes:
            continue
        word = words[index]
        op = word >> 26
        if index not in destinations and op != 3 and word != JR_RA:
            pending.append(index + 1)
            continue
        if index + 1 >= len(words):
            return False
        slot_reads, slot_writes = registers[index + 1]
        if register in slot_reads:
            return False
        survives_slot = register not in slot_writes
        if op == 3 and survives_slot:
            pc = vram + 4 * (index + 1)
            destination = (pc & 0xF0000000) | ((word & 0x03FFFFFF) << 2)
            if callee_unused is None or not callee_unused(destination):
                return False
            pending.append(index + 2)
        if index in destinations:
            if survives_slot:
                pending.append(destinations[index])
            # An unconditional branch is beq with equal registers.
            always_taken = op == 4 and (word >> 21) & 31 == (word >> 16) & 31
            if not always_taken and (survives_slot or _annuls_delay(word)):
                pending.append(index + 2)
    return True
