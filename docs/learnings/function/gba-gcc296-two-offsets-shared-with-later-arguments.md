---
title: Two far addresses made before a call, offsets in r1 and r2: two locals a later call's arguments share (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strict-aliasing
evidence: verified
date: 2026-12-25
---

What the function looked like: 66 Thumb instructions in one straight line. It sets three words of a global record, stores a
call's result to two far members (0x11C and 0x120), reloads the record, clears three words and calls three more functions.
The target makes both addresses before the call: `movs r1, #0x8e; movs r2, #0x90; ...; lsls r1, #1; lsls r2, #1; adds r6, r4, r1;
adds r4, r4, r2; bl; str r0, [r4]; str r0, [r6]`. The saved draft was 3170.

The source change, and the measured result (isolated judge; the app then recorded 0 for the function, and its own twin
carry-over matched the copy at another address):

| C | GCC 3.0 (scratch build) | GCC 2.96 |
| --- | --- | --- |
| `G->a = G->b = f();` on the global | 3010 | 3305 |
| the record in `p`, `a = (s32 *)((u8 *)p + 0x11C); p = (Game *)((u8 *)p + 0x120); *a = *(s32 *)p = f();` | 0 | 1745 |
| the offsets in `j` and `k`, then `if ((u16)(u32)p & 0x10000) { j++; k++; }` | | 200 |
| `j` and `k` set again to a later call's 0x30 and 0xB1, with a second such test on the reloaded record | | 0 |

Without `-fno-strict-aliasing` the best are 120 under both compilers: the record's reload moves above the two stores.

Why (`cc1 -da`, and `local-alloc.c`):

- `p + 0x11C` with the constant folded in makes `p` prefer the class `STACK_REG`, as in
  [the loop limit's step](gba-gcc296-loop-limit-step-local-and-stack-reg-class.md). With an offset in a register `p` prefers
  `LO_REGS` and gets r4.
- The test is of a bit a halfword can't have. Combine removes it, after both cse passes have stopped at its branch, so the
  constants stay in their locals and the test leaves no code.
- `combine_regs` ties a sum's result to an operand that dies there: `a = p + j` then puts `j` in `a`'s r6. It doesn't when the
  operand has no quantity, which is so for a local that dies more than once. Using `j` and `k` again for later constants is
  what makes them die twice, and global allocation then gives them r1 and r2.

Failed experiments that would otherwise be repeated:

- Only one offset in a local (95 at best), or only one of the two shared (155 with `j` alone, 75 with `k` alone).
- The second test left out (200), or put before `q->z = 0;` (200) or after it with the constants set before it (155).
- `j` shared with the later 0x1E8 offset instead: `j` is freed, but the rest of the order moves (1355 with `-fno-gcse`).
- Copies of the record in other locals, `do { } while (0)` around them, a dead use of `p` in a shift or a product: 275.

decomp-repair: `thumb_two_offsets_shared_with_later_arguments` takes the 1745 form to 0 in one step.

What is controlled evidence and what is one function: each lever was removed alone from one source. Both tests are levers for
GCC 2.96 and not the original's C, which was probably built with GCC 3.0
([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
