---
title: "GCC 3.0 code judged under GCC 2.96: a stack parameter read late, an argument in a saved register, and a loop that keeps its count and offset (GBA)"
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi, with -freorder-blocks or -fno-strength-reduce where said
evidence: verified
date: 2026-12-25
---

What the functions looked like and the exact compiler and flags: Thumb functions of 32 to 40 instructions in a game built by GCC 3.0
(gba-gcc-296-near-misses-are-gcc-30.md). The scores are the isolated judge's; the app recorded 0 where said.

**A fifth parameter loaded from the stack only when it is stored.** `str r3, [r2]; ldr r1, =K; ldr r3, [sp, #0x14]; adds r5, r5, r1; str r3, [r5]`.
2.96 loads it at the head, which moves the fourth parameter to `ip` and every address to `r3`. Declare it `volatile s32 arg4`: 1515 -> 0, on two
functions, both recorded with their copies. 3.0 gives the target from the plain parameter. No change (1510): `*&arg4`, a one-word record by value, `...`
after it, `-frename-registers`. A two-word record by value: 415. The first parameter, which m2c drops, is still in `r0` at the first `bl`.

**A saved register that is only copied into an argument.** `bl f; adds r6, r5, #0; adds r6, #0x20; ..; adds r3, r6, #0; bl g`. The value was set before `f`: it lives across that
call, and the scheduler moves its instructions below the `bl`, so the assembly shows them after it. `-freorder-blocks`:

| step | score |
| --- | --- |
| the saved best | 875 |
| `past = p + 8;` before `f()` | 720 |
| the size's `- 0x20` before `f()` too | 500 |
| `p` from a symbol, not a literal address | 0 |

The app recorded its copy in the ROM's second half at 0; another session held the function itself.

**A row copied to two fixed addresses.** `strh r3, [r1, r5]; ..; strh r3, [r1, r6]` with `adds r4, #1; cmp r4, #5; ble`. 2.96 turns the loop round and steps both addresses
(1285 at best over the forms tried); `-fno-strength-reduce` with the byte offset written out keeps them. Then: the addresses in `s32` locals and
`*(u16 *)(off + b) = *(u16 *)(off + a) = *src++;` (the offset comes first; with pointers 10), the table as a symbol, and the set-up in the order
`b; i = 0; a; row; src; off = 0` (the best of 360 orders). `pop {r1}` and an `r0` that nothing reuses, though the counter takes `r4`: the function returns its index.
From the saved best 1015 -> 0; the app recorded it and its copy.

decomp-repair #5739: `thumb_stack_parameter_volatile`, `thumb_call_arguments_set_before_previous_call`, `thumb_table_row_copied_to_two_fixed_places`.

What is controlled evidence and what is one function: each step is one edit on one source. The volatile, the flag and the integer addresses are levers for
2.96, not the original's C.
