---
title: gcc30 gba byte pair ternary store and state struct
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:
Four Thumb functions of one GBA program, `-Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`.

The source change, and the measured result before and after (scores, the judge used):

- A string printer with a skip character, drafted by m2c as gotos: `for (; *p != 0; p++)` with the skip in an `if`, a
  `s16` palette local and `| 0x9000` (not the sign-extended pool word `0xFFFF9000`) into the halfword store: 711 to 0.
  Exact at -O2 too.
- A count of records after a header: a typed `for (cmd++; ...)` loop in each arm of a two-case `switch`, `break` to one
  shared `return count;`: 1165 to 0 at -Os; 380 at -O2.
- A big-endian halfword from two bytes: `hi = b[4]; x = b[5]; x |= hi << 8;`, so `x` takes the register of the dying
  buffer address: 1340 to 0 at -Os; 480 at -O2. The same function needed its 0x20-byte state object declared after the
  8-byte record (frame order) and zeroed at offset 0, which m2c had read as a third call argument.
- A hex string decoder: `*p++ = c >= 'A' && c <= 'F' ? c - 0x37 : c - 0x30;` (the `if`/`else` form is 760), one cursor
  and one counter for both loops, the table as an `extern u8 []`: 0 at -Os and -O2.

Failed experiments that would otherwise be repeated:
`info[5] | (info[4] << 8)` and the other one-expression spellings (1340 to 1540), a record view of the two bytes (1645).

What is controlled evidence and what is one function:
Each is one function, measured with the isolated judge and confirmed by the app.
