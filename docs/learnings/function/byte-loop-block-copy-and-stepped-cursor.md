---
title: A popup menu's block copy as record members, and a cursor stepped then wrapped (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
An N64 popup menu handler, 264 instructions, two jump tables (the outer switch on the input code, the inner one on
the chosen item). One case restores a block of 0x2C0 bytes of a byte-aligned record (`lwl`/`swl` path beside an
`lw`/`sw` one, chosen by the alignment test at run time). Saved near-match 4830; matched with a score of 0.

The source change, and the measured result before and after (scores, the judge used):
A typed rewrite was exact at the second compile (2540 with `return 0` early returns, which give `move $v0, $zero` in
the jumps' slots; 0 with one `return 0` at the end). From the saved near-match, three edits (app's judge):

- the byte loop (`d[i] = s[i]` sixteen a pass) written as `((struct { u8 pad[A]; Blk v; } *) &S)->v = ((struct { u8
  pad[B]; Blk v; } *) &S)->v;`: 4830 -> 565. The same copy through `(u8 *) &S + A` casts gave 1520: each address is
  folded into a symbol of its own instead of one base register with two offsets.
- `t = p->cur - 1; w = (t + n) % n; p->cur = t; p->cur = w;` written `p->cur--; p->cur = (p->cur + n) % n;`
- the `do { f(); } while (0);` round the call after it opened. The last two only together: 565 -> 0.

decomp-repair rules `byte_loop_block_copy_record_member` and `predecrement_wrap_field_twice` make these steps.

Failed experiments that would otherwise be repeated:
From the near-match, the field step alone is worse (5065), with the copy 665; opening the call's one-shot scope
without it is worse too (1715).

What is controlled evidence and what is one function: one function.
