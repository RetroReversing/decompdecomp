"""search_rom: find an instruction sequence or a byte pattern anywhere in the original game.

Hand sessions on a ROM project asked the same questions again and again with their own scripts: which other functions
load this constant, which ones begin with this prologue, where is a table of pointers into this function, where else do
these bytes occur. get_callers and find_similar answer part of it (calls; a whole function's shape), but nothing
searched the code and data for an arbitrary shape. This does, read-only, over what the project already holds:

- `instructions`: one regular expression per instruction, separated by `;`, matched against the instructions of every
  function one after the other (`lui .*; addiu .*, 0x5478`). The console reads its own listings
  (`Console.listing_instructions`): splat's, luvdis's and the PS3's are written differently. An instruction is
  written as the stored assembly writes it, `op operands` with `, ` between operands, and the matches are
  case-insensitive searches, so `lw .*\\(\\$sp\\)` works.
- `bytes`: hexadecimal bytes or words with `?` for any nibble (`3C02???? 2442????`), searched through the whole ROM
  image, so data, jump tables and code no function covers are found too. A hit says where the ROM holds it, where the
  game loads it, and which function it lies in.

An answer of no places says what was searched: functions whose assembly gave no instructions are counted, and a project
where none did is an error, never "0 places" (a GBA game answered that to every pattern).

The search never changes the project and never compiles."""
from __future__ import annotations

import re

from ..network import NetworkError

LIMIT = 20
MAX_LIMIT = 100
MAX_PATTERN = 400
MAX_STEPS = 12
MAX_BYTES = 64
BATCH = 400
KINDS = ("instructions", "bytes")


def parse_instructions(text: str) -> list[re.Pattern]:
    """The regular expressions of `a; b; c`, one per instruction. A malformed one is an error the agent can act on."""
    if not isinstance(text, str) or not text.strip():
        raise NetworkError("Give a pattern: one regular expression per instruction, separated by `;` "
                           "(`lui .*; addiu .*, 0x5478`).")
    if len(text) > MAX_PATTERN:
        raise NetworkError(f"The pattern is longer than {MAX_PATTERN} characters; search for its distinctive part.")
    steps = [part.strip() for part in text.split(";")]
    if not 1 <= len(steps) <= MAX_STEPS or not all(steps):
        raise NetworkError(f"Give 1 to {MAX_STEPS} instructions, each a non-empty regular expression, "
                           "separated by `;`.")
    found = []
    for step in steps:
        try:
            found.append(re.compile(step, re.I))
        except re.error as error:
            raise NetworkError(f"`{step}` is not a regular expression ({error}).") from None
    return found


def match_function(rows: list[tuple[int, str]], patterns: list[re.Pattern]) -> list[int]:
    """The positions in `rows` where the patterns match that many consecutive instructions."""
    width = len(patterns)
    first = patterns[0]
    return [i for i in range(len(rows) - width + 1)
            if first.search(rows[i][1]) and all(p.search(rows[i + k][1]) for k, p in enumerate(patterns) if k)]


def parse_bytes(text: str) -> tuple[re.Pattern, int, bool]:
    """(regular expression over bytes, length, whether it is whole words) of `3C02???? 2442????`; `?` is any nibble.
    Spaces, commas and a `0x` before a group are ignored."""
    if not isinstance(text, str) or not text.strip():
        raise NetworkError("Give hexadecimal bytes or words, `?` for any nibble (`3C02???? 2442????`).")
    groups = [g for g in re.split(r"[\s,]+", text.strip()) if g]
    groups = [g[2:] if g[:2].lower() == "0x" else g for g in groups]
    digits = "".join(groups)
    if not re.fullmatch(r"[0-9A-Fa-f?]+", digits) or len(digits) % 2:
        raise NetworkError("Bytes are pairs of hexadecimal digits, `?` for any digit (`3C02???? 2442????`).")
    if len(digits) // 2 > MAX_BYTES:
        raise NetworkError(f"Search for at most {MAX_BYTES} bytes at a time.")
    if all(c == "?" for c in digits):
        raise NetworkError("A pattern of only `?` matches everywhere; give at least one known digit.")
    parts = []
    for i in range(0, len(digits), 2):
        high, low = digits[i], digits[i + 1]
        if high == "?" and low == "?":
            parts.append(b".")
        elif high == "?" or low == "?":
            values = [(n << 4) + int(low, 16) if high == "?" else (int(high, 16) << 4) + n for n in range(16)]
            parts.append(b"[" + b"".join(re.escape(bytes([v])) for v in values) + b"]")
        else:
            parts.append(re.escape(bytes([int(high + low, 16)])))
    words = all(len(g) == 8 for g in groups) or (len(digits) % 8 == 0 and len(groups) == 1)
    return re.compile(b"".join(parts), re.S), len(digits) // 2, words


def find_bytes(rom: bytes, pattern: re.Pattern, step: int, limit: int) -> tuple[list[int], bool]:
    """(offsets of the pattern in the ROM that are multiples of `step`, whether there were more than `limit`)."""
    hits = []
    at = 0
    while len(hits) <= limit:
        m = pattern.search(rom, at)
        if m is None:
            break
        if m.start() % step:
            at = m.start() + 1
            continue
        hits.append(m.start())
        at = m.start() + 1
    return hits[:limit], len(hits) > limit


def _functions(net, proj, status: str):
    """Rows of the project's functions, a batch at a time (a game can have tens of thousands of them)."""
    store = net.project_store(proj["id"])
    where, args = "project_id=? AND id>?", []
    if status != "all":
        where += " AND status=?"
        args = [status]
    last = 0
    while True:
        rows = store.all(f"SELECT id, name, vram, size, status, asm, meta FROM functions WHERE {where} ORDER BY id LIMIT ?",
                         proj["id"], last, *args, BATCH)
        if not rows:
            return
        yield from rows
        last = rows[-1]["id"]


def search_instructions(net, slug: str, pattern: str, limit: int, status: str) -> str:
    patterns = parse_instructions(pattern)
    if status not in ("all", "open", "matched", "asm"):
        raise NetworkError("status is all, open, matched or asm.")
    proj = net._project(slug)
    console = net.console(proj)
    hits, searched, unread, more = [], 0, 0, False
    for fn in _functions(net, proj, status):
        rows = console.listing_instructions(fn) if fn["asm"] else []
        # (a function shortened later can keep its old listing: what is past its end is another function's code)
        rows = [row for row in rows if row[0] < fn["vram"] + fn["size"]]
        if not rows:
            unread += 1
            continue
        searched += 1
        for i in match_function(rows, patterns):
            if len(hits) >= limit:
                more = True
                break
            hits.append((fn, rows[i:i + len(patterns)]))
        if more:
            break
    if unread and not searched:
        raise NetworkError(f"search_rom could not search: none of the {unread} function(s)"
                           + (f" with status {status}" if status != "all" else "")
                           + " has assembly it reads instructions from. This is not a \"no match\": read a function "
                           "with get_assembly, or search with kind=\"bytes\".")
    skipped = (f"{unread} more function(s) could not be searched: their stored assembly shows no instructions "
               "(missing, or only data); kind=\"bytes\" covers them." if unread else "")
    head = f"{len(hits)}{'+' if more else ''} place(s) in {searched} function(s) match `{pattern.strip()}`"
    if not hits:
        return head + (" (status " + status + ")" if status != "all" else "") + "." + (" " + skipped if skipped else "")
    lines = [head + ("; the first " + str(limit) + " are shown, so narrow the pattern or raise limit." if more else ":")]
    for fn, rows in hits:
        lines.append(f"- {fn['name']} at 0x{rows[0][0]:08X} ({fn['status']})")
        lines += [f"    {address:08X}: {text}" for address, text in rows]
    if skipped:
        lines.append(skipped)
    return "\n".join(lines)


def search_bytes(net, slug: str, pattern: str, limit: int) -> str:
    regex, length, words = parse_bytes(pattern)
    proj = net._project(slug)
    console = net.console(proj)
    rom, segments = net._rom(proj)
    # A pattern of whole words is an instruction or a table entry, which never starts in the middle of one: only
    # where the console's instructions can start (4 bytes; 2 where the games have Thumb code)
    step = console.code_alignment if words else 1
    offsets, more = find_bytes(rom, regex, step, limit)
    head = f"{len(offsets)}{'+' if more else ''} place(s) in the ROM hold {length} byte(s) like `{pattern.strip()}`"
    if not offsets:
        elsewhere = step > 1 and find_bytes(rom, regex, 1, 1)[0]
        return (head + (f" at a multiple of {step} bytes, where whole words are searched; it is at ROM "
                        f"0x{elsewhere[0]:X}, so write it as separate bytes to search every offset" if elsewhere else "")
                + "." + ("" if console.big_endian else " Bytes are given in the ROM's order, and this game is "
                         "little-endian: the word 0x12345678 is written 78563412."))
    store = net.project_store(proj["id"])
    lines = [head + ("; the first " + str(limit) + " are shown, so give more bytes or raise limit." if more else ":")]
    for offset in offsets:
        segment = next((s for s in segments if s.rom_start <= offset < s.rom_end), None)
        where = f"ROM 0x{offset:X}"
        if segment is not None:
            address = segment.vram + offset - segment.rom_start
            where += f", loads at 0x{address:08X}"
            if segment.exclusive_ram_id:
                where += f" (overlay {segment.name})"
        fn = store.one("SELECT name, size FROM functions WHERE project_id=? AND rom_offset<=? AND rom_offset+size>? "
                       "ORDER BY rom_offset DESC LIMIT 1", proj["id"], offset, offset)
        if fn:
            where += f", inside {fn['name']}"
        lines.append(f"- {where}: {rom[offset:offset + length].hex(' ', 4)}")
    return "\n".join(lines)


def run(net, agent, slug: str, pattern: str, kind: str = "instructions", limit: int = LIMIT, status: str = "all") -> str:
    """The search_rom tool."""
    if kind not in KINDS:
        raise NetworkError("kind is `instructions` (a sequence of instructions, one regular expression each) or "
                           "`bytes` (hexadecimal, `?` for any digit).")
    try:
        limit = max(1, min(int(limit), MAX_LIMIT))
    except (TypeError, ValueError):
        raise NetworkError(f"limit is a number from 1 to {MAX_LIMIT}.") from None
    if kind == "bytes":
        return search_bytes(net, slug, pattern, limit)
    return search_instructions(net, slug, pattern, limit, status)
