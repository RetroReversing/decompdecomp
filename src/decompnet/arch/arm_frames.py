"""A stack frame too large for `add sp, #imm`, written as one m2c reads.

Thumb's `add sp` takes at most 508, so a compiler moves a larger frame through a register: `ldr r4, =-0x224; add sp, r4`
on the way in, `movs r3, #0x89; lsls r3, r3, #2; add sp, r3` on the way out. m2c takes neither as the frame, reads
every stack slot as an incoming argument or an unset one, and the draft never compiles, so the function gets no score
(a cheat device's 0x224-byte frame). Only the text m2c reads is changed: the target and the judge never see it.
"""

from __future__ import annotations

import re

_LABEL = re.compile(r"^\s*([.\w$]+):\s*(.*)$")
_DIRECTIVE = re.compile(r"(?:thumb_func_start|non_word_aligned_thumb_func_start|arm_func_start|glabel|\.thumb|\.arm|\.code|"
                        r"\.align|\.balign|\.text|\.syntax|\.type|\.size|\.global|\.globl|\.section)\b")
_POOL = re.compile(r"\.(?:4byte|word|long)\s+(-?(?:0x[0-9A-Fa-f]+|\d+))$")
_ALIASES = {"sb": "r9", "sl": "r10", "fp": "r11", "ip": "r12"}
_REGISTER = re.compile(r"\b(r\d+|sb|sl|fp|ip|sp|lr|pc)\b(?:\s*-\s*(r\d+))?")
_BRANCH = re.compile(r"b(eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le|al)?(?:\.[nw])?$")
_NUMBER = r"#(-?(?:0x[0-9A-Fa-f]+|\d+))"
# what writes its first register without reading it: always, or with a second and a third operand
_WRITES = {"ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldsb", "ldsh", "adr", "mov", "movs", "mvn", "mvns", "neg", "negs"}
_WRITES_WITH_THREE = {"add", "adds", "sub", "subs", "lsl", "lsls", "lsr", "lsrs", "asr", "asrs", "and", "ands", "orr",
                      "orrs", "eor", "eors", "mul", "muls", "rsb", "rsbs", "bic", "bics"}
MARK = "large Thumb frames"  # what a stored draft's inputs gain when this changes its assembly: it is made again


def _lines(asm: str):
    """(line number, label, instruction) for each line: comments dropped, a label apart from what follows it."""
    for number, line in enumerate(asm.split("\n")):
        text = re.sub(r"/\*.*?\*/|(?:@|//).*$", "", line).strip()
        label = ""
        if found := _LABEL.match(text):
            label, text = found[1], found[2].strip()
        if _DIRECTIVE.match(text):
            text = ""
        if label or text:
            yield number, label, text


def _split(text: str) -> tuple[str, str]:
    mnemonic, _, operands = text.partition(" ") if " " in text.split("\t")[0] else text.partition("\t")
    return mnemonic.lower(), operands.strip()


def _registers(operands: str) -> list[str]:
    found = []
    for first, last in _REGISTER.findall(operands):
        first = _ALIASES.get(first, first)
        if last and first[1:].isdigit():
            found += [f"r{n}" for n in range(int(first[1:]), int(last[1:]) + 1)]
        else:
            found.append(first)
    return found


def _dead_after(register: str, items: list, start: int, labels: dict) -> bool:
    """Whether no path from `items[start]` reads `register` before it writes it or the function returns. Anything
    this can't follow (data, a jump through a register) counts as a read."""
    argument = register in ("r0", "r1", "r2", "r3")
    pending, seen = [start], set()
    while pending:
        at = pending.pop()
        while at not in seen:
            if at >= len(items):
                return False
            seen.add(at)
            text = items[at][2]
            at += 1
            if not text:
                continue
            if text.startswith("."):
                return False
            mnemonic, operands = _split(text)
            registers = _registers(operands)
            if mnemonic in ("bl", "blx"):
                if argument or register in registers or operands.endswith(f"_call_via_{register}"):
                    return False
                continue
            if branch := _BRANCH.match(mnemonic):
                if operands not in labels:
                    return False
                pending.append(labels[operands])
                if branch[1] in (None, "al"):
                    break
                continue
            if mnemonic == "bx" or (mnemonic == "mov" and registers[:1] == ["pc"]):
                if register in registers or register in ("r0", "r1") or (mnemonic == "mov" and registers[1:] != ["lr"]):
                    return False
                break
            if mnemonic == "pop":
                if register in registers:
                    break
                if "pc" in registers:
                    if register in ("r0", "r1"):
                        return False
                    break
                continue
            if mnemonic.startswith("ldm"):
                base, _, listed = operands.partition("{")
                if register in _registers(base):
                    return False
                if register in _registers(listed):
                    break
                continue
            if register not in registers:
                continue
            parts = [part.strip() for part in operands.split(",")]
            plain_write = mnemonic in _WRITES or (mnemonic in _WRITES_WITH_THREE and len(parts) >= 3)
            if (not plain_write or _registers(parts[0]) != [register]
                    or register in _registers(",".join(parts[1:]))):
                return False
            break
    return True


def _value(register: str, items: list, end: int, pool: dict) -> tuple[int, list[int]] | None:
    """What `register` holds at `items[end]` as built before it, and the lines that build it: a pool load, or `movs`
    with the shifts and negation after it. The compiler may schedule other instructions between them (`ldr r4; movs
    r0, #0; add sp, r4`); a label, a branch or a call between them is not followed."""
    steps, built, at = [], [], end
    while at > 0 and not items[at][1]:
        at -= 1
        number, _, text = items[at]
        if not text or text.startswith("."):
            return None
        mnemonic, operands = _split(text)
        registers = _registers(operands)
        if _BRANCH.match(mnemonic) or mnemonic in ("bl", "blx", "bx", "pop") or registers[:1] == ["pc"]:
            return None
        if register not in registers:
            continue
        operands = operands.replace(" ", "")
        name = re.escape(register)
        built.append(number)
        if mnemonic == "ldr" and (found := re.fullmatch(rf"{name},(=?)([.\w$-]+)", operands)):
            word = found[2] if found[1] else pool.get(found[2])
            try:
                value = int(word, 0)
            except (TypeError, ValueError):
                return None
        elif mnemonic in ("mov", "movs") and (found := re.fullmatch(rf"{name},{_NUMBER}", operands)):
            value = int(found[1], 0)
        elif mnemonic in ("lsl", "lsls") and (found := re.fullmatch(rf"{name},(?:{name},)?{_NUMBER}", operands)):
            steps.append(int(found[1], 0))
            continue
        elif mnemonic in ("neg", "negs") and operands in (f"{register},{register}", register):
            steps.append(None)
            continue
        else:
            return None
        for shift in reversed(steps):
            value = -value if shift is None else value << shift
        value &= 0xFFFFFFFF
        return (value - (1 << 32) if value >> 31 else value), built
    return None


def large_frames_as_immediates(asm: str) -> str:
    """`asm` with each large frame's `add sp, rN` written as `sub sp, #K` or `add sp, #K`. Unchanged unless every
    such `add` is understood, its register is not read afterwards, and the way in and every way out agree on K."""
    if not re.search(r"\badd\s+sp\s*,\s*(?:sp\s*,\s*)?r\d", asm):
        return asm
    items = list(_lines(asm))
    labels = {label: at for at, (_, label, _) in enumerate(items) if label}
    pool = {label: found[1] for _, label, text in items if label and (found := _POOL.match(text))}
    changes, sizes = [], {"sub": set(), "add": set()}
    for at, (number, _, text) in enumerate(items):
        if not text:
            continue
        mnemonic, operands = _split(text)
        found = mnemonic == "add" and re.fullmatch(r"sp,(?:sp,)?(r\d)", operands.replace(" ", ""))
        if not found:
            continue
        built = _value(found[1], items, at, pool)
        if not built or not _dead_after(found[1], items, at + 1, labels):
            return asm
        value, building = built
        way = "sub" if value < 0 else "add"
        sizes[way].add(abs(value))
        changes.append((building, number, way, abs(value)))
    if len(sizes["sub"]) != 1 or sizes["sub"] != sizes["add"]:
        return asm
    lines = asm.split("\n")
    for building, last, way, size in reversed(changes):
        lines[last] = re.match(r"\s*(?:[.\w$]+:\s*)?", lines[last])[0] + f"{way} sp, #0x{size:X}"
        for number in building:  # (from the last up, so the earlier ones keep their places; a label stays)
            label = re.match(r"\s*[.\w$]+:", lines[number])
            lines[number:number + 1] = [label[0]] if label else []
    return "\n".join(lines)
