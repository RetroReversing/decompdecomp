---
title: m2c's alignment-tested word copy arms are record assignments; the draft then closes by library steps
kind: function
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 230-instruction save routine of an N64 game, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. It copies
one 0x94C-byte record (source 2-aligned, so a runtime alignment test) and two 0x50-byte records. m2c drafts each copy
as two arms of four word copies (`M2C_UNALIGNED32` and `s32`), which does not link (21472; the best kept one 18487).

The source change, and the measured result before and after (scores, the judge used):

- Typed rewrite: char-array record types assigned with `=`, a record view of the state with `memsetBytes` and the
  loops as `while (1)` with `break` (not `for`, not a `while` with the bound in its condition: 660 to 2080), two
  `static __inline__` name tests: 1565 at once with `for` loops, 10 with `while (1)`, 0 with the list element written
  `D[s->names]` instead of `s->names[D]` (the only change: the operand order of one `addu`).
- From the untouched draft, by library steps alone: rule `m2c_alignment_tested_word_loops_memcpy` (21472 -> 3368),
  `goto_backward_loop` twice (-> 570), `target_call_arity` (-> 10), `m2c_value_temporaries_readback` (-> 0).

Failed experiments that would otherwise be repeated:

`unaligned_word_memcpy` (a `__builtin_memcpy` per word) stops at 7909: the copies are one block copy each.

What is controlled evidence and what is one function:

One function. The rule's emitted child was judged by the app's judge in isolation; the typed source was accepted by
the app.
