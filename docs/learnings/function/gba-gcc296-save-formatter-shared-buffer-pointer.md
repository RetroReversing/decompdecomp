---
title: One buffer pointer for both halves of a save formatter, and a checksum address stepped up and down (GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 182-instruction Thumb function (141 of code, the rest
literal pools) that formats a save area. It clears and fills a block map, writes it twice in a loop, then fills a second buffer and
writes that one twice. The saved bests, integer bases and `do` loops, were 10505 here and 10940 for its copy at another address. The
game is GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md) judged under 2.96 at the project's plain flags.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for the function, and matched
its copy from the same C):

| step | GCC 3.0 `-O2` | 2.96 |
| --- | --- | --- |
| typed C, `for` loops, buffers as `(u16 *)0x02000030` | 10655 | 11045 |
| the buffers and the state pointer as `extern` symbols | 6255 | 6235 |
| each buffer through a pointer local | 3105 | 3180 |
| the second loop with a counter of its own | 3035 | 3110 |
| both buffers through the same pointer local, `map = D_A; .. map = D_B;` | 0 | 3605 |
| `sum = &map[0x2FFE]; sum++; sum--;` before the first checksum call, `sum` in both | | 60 |
| the fill's length in a local set before the loop, `size = 0x6000;` | | 0 |

2.96 was judged with `-freorder-blocks` in the rows above the last; the last two rows give the same score without it, so the function
needs no profile of its own.

The rules:

- When two buffers used one after the other sit in the same saved register in the target, try one pointer local for both.
- In `f(p, 0x5FFC, &p[0x2FFE], ..)` the length is also the byte offset. 2.96's cse makes the address from the length's register, which
  gives the length a use more and a low register; 3.0 keeps the constant in the sum (`adds r3, r2, #0; adds r3, r3, r7` in the
  target). Stepping the pointer up and down hides the shared constant and leaves no code.
- `movs r2, #0xC0; adds r0, r7, #0; lsls r2, r2, #7; movs r1, #0xFF` before a call: 3.0's `update_equiv_regs` moves a constant used
  once down to its use. 2.96's does so only when the constant is set in another basic block, so set it in a local before the loop.

Failed experiments that would otherwise be repeated:

- The length in a local, stepped or not, before either call: no change (3605). The address as a sum in two steps: 3580.
- The stepped address in the first checksum call only: 3720. Both calls must read the local.
- At 60, with the length's local set in the call's own block: a local for `0xFF`, stepped pointers, a copy of the pointer, callee
  prototypes: all 60. With the length set early but the callee returning a word: 60 again. It has to be `void`.
- `-fno-gcse`, `-fno-strength-reduce`, `-frename-registers`, `-fno-rerun-cse-after-loop`, `-fno-rerun-loop-opt` and `-O2`'s passes at `-O1`: all worse.

decomp-repair #5787: `thumb_buffer_end_address_known_to_registers` (3605 -> 60), then `thumb_shifted_length_argument_head_local`
(60 -> 0).

What is controlled evidence and what is one function: each row is one edit on one source. The shared constant was read in cse's dumps
of both compilers, the moved constant in both `local-alloc.c`. The stepped address and the early length are levers for 2.96, not the
original's C; the 3.0 row at 0 is the plain source.
