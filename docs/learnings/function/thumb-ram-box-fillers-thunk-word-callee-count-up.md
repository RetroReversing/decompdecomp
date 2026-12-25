---
title: Two Thumb box fillers over a work-RAM call, the bound parameter stepped in place and a drawer that returns a word (GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: two GBA box fillers of one cartridge (48 and 70
instructions), siblings of `thumb-halfword-literal-store-through-record.md`, `camelot-gcc -O2 -mthumb -mthumb-interwork
-mcpu=arm7tdmi`. They store a map pointer and a fill halfword to globals and call one work-RAM routine a row, through
`_call_via_r3`, `r4` or `r6`, which earlier agents had drafted as plain functions.

The source change, and the measured result before and after (scores, the isolated judge; the app records both matched):

48 instructions, 1820 -> 0:
- the thunk calls as `extern void D_0300XXXX(s32, s32, s32) __attribute__((long_call));`. The call through r3 had been drafted
  with the routine's address as a fourth argument. This callee is `void`: with `s32` the exact C scores 120;
- the target copies the loop's bound at its head (`subs r1, #1; cmp r1, #0; ble; adds r4, r1, #0`): the parameter is stepped
  in place and the loop counts up, `arg1--; .. for (i = 0; i < arg1; i++)`. `i < arg1 - 1` in the header: 80;
- both halfword stores through a one-member record (plain: 1480), each with a local of its own;
- the row's start value set before the first store.

70 instructions, 1485 -> 0: the thunk calls by name (210), then the game's own number drawer, called twice with its result
unread, declared `s32` instead of `void`: r0 is then loaded last in the first call, as in the target. Plain
`D = 0xFF;` stores are exact here, since the address stays in a saved register for both.

Failed experiments that would otherwise be repeated: for the 48-instruction one, a `static inline` setter (1350) and a
`(u16)` cast on the row (485); for the 70-instruction one, a loop bounded by the row itself, `for (y = 0x90; y < 0x9F; y++)`
(2600). Any other spelling of the drawer's prototype (narrow types, none, varargs) changes nothing: only the return type does.

What is controlled evidence and what is one function: each edit was varied alone against the exact C. Each function has a copy
0x80000 above, which the same source matches. Whether a callee returns a word is decided for each callee, by its own calls.
decomp-repair #5712 has the rules: `thumb_callee_returns_word_first_argument_last`,
`thumb_guarded_countdown_bound_param_count_up`, and one more site of `thumb_work_ram_thunk_call_long_call`. With
`thumb_constant_address_casts_as_externs`, `thumb_halfword_literal_store_through_record` and `run_weight_scope` they lead from
the earlier bests to 0.
