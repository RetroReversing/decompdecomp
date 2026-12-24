---
title: SN 2.8.1 - a never entered loop stops the second CSE pass where do-while(0) does not
kind: finding
compiler: sn-n64-281 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an N64 matrix function of about 900
instructions. Three rotation matrices built by inline helpers, then two inline 4x4 multiplies. The target loads 1.0f
again for the products and reads the just stored matrix values from the stack; a plain typed rewrite kept both in
registers across the whole block. sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32` (the target
never uses an odd float register; with `-mfp64` the exact source scored 19397).

The source change, and the measured result before and after (scores, the judge used):
- `{ s32 n; for (n = 0; n != 0; n++) {} }` before the first multiply and after the second: 23002 -> 0 (app judge).
  Only the first: 927. Only the second: 19863. It leaves no instruction. rerun-cse-after-loop runs after the loop
  pass and ignores loop notes, so `do { } while (0)` stops only the first pass; the loop's label stops both.
- The inline rotation helpers' chained assignments (`m[0][1] = m[0][2] = ... = 0.0f`) give the target's descending
  zero stores; their order among the other stores mattered (2092 -> 1132).
- A call's `p->items[i].member` argument written as `off = i * sizeof(p->items[0]) + offset` then
  `off + (u8 *) p->items`: 205 -> 0 (the target adds the member offset before it loads the base).

Failed experiments that would otherwise be repeated: `do { } while (0)` anywhere (24926 at best with the rest the
same), `while (0) {}` (no change), `for (n = 0; n < 1; n++)` around the multiply (20548), other compilers and `-O1`.
`-fno-rerun-cse-after-loop` came close (9185) and is not needed.

What is controlled evidence and what is one function: one function. decomp-repair rules
`never_entered_loop_after_call` and `element_member_offset_local` reproduce both steps from the source before them.
