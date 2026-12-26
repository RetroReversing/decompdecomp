---
title: One ROM address loaded into two registers in a row: a segment's end and the next one's start
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

The game thread of an N64 game, 259 instructions. A call that copies a ROM segment, `f(heap, start, end - start, next)`, loads one address twice:
`lui $a2, %hi(E); addiu $a2, ..; lui $a3, %hi(E); addiu $a3, ..; subu $a2, $a2, $a1`. With one name in the C, GCC loads it once and subtracts
from `$a3`, whatever the casts.

The source had two linker symbols there: the end of one segment and the start of the next. An automatic name carries its address, so its second
spelling is another symbol at the same place, which both the judge and the exported rebuild resolve: `extern u8 D_D0D390[], D_00D0D390[];`
and `f(heap, D_A8DDE0, D_00D0D390 - D_A8DDE0, D_D0D390)`.

Measured with the app's judge: the typed C 505 -> 0 with this one change. Casts of either operand to `s32` or `u32` stay at 505. m2c's
`&E - (s32) &A` on word externs scores better (305) and is wrong: it scales the integer by four.

The rest of that function was a typed rewrite: a `for (;;)` for m2c's goto loop (978 -> 0 on its own; a goto loop gets no loop pass, so the
table's address is not hoisted into `$s2`/`$s3`), three `else if` arms, the demo table as one 0x34-byte record array, and the counter's zero
before the start-up guards.

Verified on this function. decomp-repair rules `rom_end_start_symbol_two_names` and `counter_zero_start_before_call_guards` (#6549);
`goto_backward_loop` and `typed_record_loops` already do the loop and the table.
