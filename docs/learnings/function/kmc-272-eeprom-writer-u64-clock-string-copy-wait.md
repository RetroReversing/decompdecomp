---
title: EEPROM writer with a busy wait: 64-bit clock global, a four-byte string literal, a constant set just before the wait
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 131-instruction N64 function fills a 0x20-byte record on the stack, writes it to EEPROM and waits 15 ms:
`while (OS_CYCLES_TO_USEC(osGetTime()) < start + timeout) {}`. The saved best (4255) had four faults, scored alone and
together:

- the 64-bit clock rate written as `((u64) HI << 32) | LO` on two `u32` symbols: one `extern u64`, 875 alone;
- `lui $at, %hi(S); lwl $v0, %lo(S)($at); lui $at, %hi(S+3); lwr ..` with no `addiu`: a string literal copied by the
  built-in `memcpy(p, "xyz", 4)`, 3600 alone. A struct assignment from an `extern` symbol of any type, and `memcpy`
  from that symbol, form the address first (`lui $a1; addiu $a1`). The literal's bytes must be the ROM's;
- `move $s5, $v0` in the slot of the *next* call: the EEPROM call's result, not the `void` call's after it, 4195 alone;
- `timeout = 15000;` written just before the first clock read, not at the top (its `li` fills that call's slot), 4005.

All four: 0. The `s32` constant must stay a local of the function: passed as a literal to a `static inline` wait, GCC
folds it into the 64-bit sum (`addiu; sltiu`), three saved registers fewer.

Library rules: `u32_halves_joined_u64_global`, `m2c_saved_result_of_previous_call` (decomp-repair #6789); with them the
older `loop_invariant_key_copy` does the constant, 505. The literal needs the ROM's data: on the repair list.
