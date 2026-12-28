---
title: agbcc a state setter's flag sweep is its neighbour's C with one member moved; the stored byte is tested through an s16 copy
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-28
---

A 72-instruction GBA function (The Land Before Time, `sub_08012F08`, `agbcc -mthumb-interwork -O2`): it keeps the old
state halfword, stores its `u8` parameter over it (plus one when not zero) and, when the state changed, ORs a flag into a
four-word array and into every record of a pointer table. The saved best was 270, registers only.

**Look at the function next door first.** The matched function just before it has the same instructions but two member
offsets and two branches. Its typed C, judged with the exact judge:

- only the function's name changed: 700;
- the state member moved from 0xBC to 0xBE: 400;
- both flag tests un-negated instead: 300;
- both: 0.

**From the saved best, without the neighbour**, three things were wrong:

- `mask = 0x10000; bit = 0x80;` set between the guard and its `do`: literals in the loop, 270 -> 50. loop.c hoists them to
  the same place, but as pseudos made after the loop's address, so global.c colours them in another order.
- The head. `old = p->state` comes before the parameter's copy; the copy is a `u16` that is stored, and an `s16` copy of
  it is tested. That adds two shifts that later passes delete, but the old value's life is counted with them (13 -> 17
  insns), so its priority (0.118) falls below the global address's (0.129), which then gets `r4`. Alone: 50 -> 205.
- The table sweep is a plain `while (i < p->count)`, not a guard and a do-while. The body then reads the global through a
  second register (`adds r7, r4, #0`) and the test through the first. Alone: 50 -> 785.

The last two together: 50 -> 0.

Failed: a `u16` parameter copy without the `s16` one (50); one counter for both loops, or the table read as a subscript
(both 50); the head read through the global each time with `M2C_FIELD` casts (590: the scalar store makes agbcc reload
the pointer, a record member's store does not).

decomp-repair rules `thumb_guarded_loop_literal_locals_inline` and `thumb_stored_byte_parameter_signed_test_while`
(#7848) make the steps from the saved best. Fitting a look-alike's C is MIPS only in the app
(`twin_drafts`, `twin_fit_autopilot`); it is on the repair list for ARM.
