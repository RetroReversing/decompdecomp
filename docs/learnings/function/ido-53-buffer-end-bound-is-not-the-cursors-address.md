---
title: A cursor compared with its own address is the end of the buffer before it (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`aero-fighters-assaul/func_80226D14` (300 instructions, recorded as `ido-7.1`, saved best 11942): ten times over, a `u16` count is read from a
stream, room for that many halfwords is taken from a static scratch buffer through a global cursor, and the halfwords are copied there.
m2c writes the overflow test as the cursor compared with its own address, `if (t >= (u32) &G)`. The target keeps `&G` in `$s1` for the
cursor's loads and stores, and still writes the same address out again (`lui $t2; addiu $t2, $t2, %lo(G)`) for each test.

The source change, and the measured result before and after (scores, the judge used):

- **The bound is another symbol:** the end of the buffer that lies just before the cursor, `&gResLoadScratchBuf[1000]`
  (0x80275250 + 2000 bytes = the cursor's address, 0x80275A20).
- **The cursor is a pointer:** `extern u16 *G; G += list->count; if (G >= &buf[1000])`.
- **The compiler:** `sll $t3, $a2, 1; or $a2, $t3, $zero` before each copy call (a fresh temporary, then a move) is IDO 5.3; 7.1 shifts
  `$a2` in place.

Written typed from the target (`{ u16 *data; u16 count; }` records) it was exact at the first compile under `ido-5.3` (`fast_judge.py`,
confirmed by the app) and 2270 under `ido-7.1`.

From m2c's untouched draft, under `ido-5.3`:

| step | score |
|---|---|
| draft | 29426 |
| `m2c_bump_buffer_cursor_byte_pointer` (decomp-repair #5910): byte pointer, `G += n * 2`, `G >= (u8 *) &G` | 25155 |
| the ten bounds as `&buf[2000]`, by hand (it needs the symbol table) | 0 |

Failed experiments that would otherwise be repeated:

- The right bound behind an integer cast, `G >= (u32) &buf[1000]` with `extern u32 G`: 27023 to 29146. IDO shares the cast between the
  tests and spills it to the frame at each call (the frame grows from 0x20 to 0x50).
- The step written `G = G + (n * 2)` on a byte pointer: 720, register rows only (the count is shifted before the cursor is read). `G += n * 2`
  is 0; so is `G += n` on a `u16 *`.

What is controlled evidence and what is one function:

One function, each row judged on its own. Of this project's 2,664 stored drafts only this one steps and tests a cursor this way.
