---
title: GBA functions with no score because m2c's call through a literal address does not compile (GCC 3.0)
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: three Thumb functions of 42 to 56 instructions with no saved score.
Each calls through a function pointer at a fixed work-RAM address (`ldr r3, =ADDR; ldr r3, [r3]; bl _call_via_r3`). m2c prints
`*(T (**)(args))ADDR(args)`, which C parses as a cast of a call: "called object is not a function". Parenthesised,
`(*(T (**)(args))ADDR)(args)`, the drafts compile (rule `m2c_literal_address_call_parenthesised`).

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

- A `u16` callee result kept raw across a second call (`adds r4, r0; .. bl g; lsls r4; ldr r3, =K; lsrs r4`): a `u16` prototype extends at
  the first call (1135). `s32` prototype, `res = 0; r <<= 16; r >>= 16; if (r == K) res = 1;` with `u32 r`: 0. `(u16)r == K` in the
  compare loads the constant before the shifts (460).
- m2c's `if (x != 1) { if (x >= 1U) { if (x != 2) { .. } } }` tree is a `switch` on 0 to 3: with the frame written as one record, 350 -> 0.
- `ldr r3, =FUNC+1; cmp r3, #0; beq` is a plain `if (sub_X)`: GCC 3.0 does not fold the test of a function's address. m2c prints the
  number, which is folded. A pointer called with no arguments needs `void (**)(void)`: with `()` the callee goes through r0.

Failed experiments that would otherwise be repeated: under camelot-gcc the first function needs `-freorder-blocks` as well (550 without).

What is controlled evidence and what is one function: one function each.
