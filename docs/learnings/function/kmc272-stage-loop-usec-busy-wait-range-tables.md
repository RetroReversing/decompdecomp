---
title: A stage loop: OS_CYCLES_TO_USEC busy waits as two while loops, offset tables as start/end records (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 323-instruction N64 function: some thirty byte and word globals set, assets loaded in nested `if`s, and two waits with
`jal osGetTime; sll 6; srl 26; or; jal __udivdi3` twice each and `sltu; bnel; bne; sltu; bnez` after them. Saved best 4490, with
gotos. Written from the target it was 0 at the first compile (the app's judge):

- the wait is `while (f() != 0) { u32 end = (u32) (osGetTime() * 64 / 3000) + 30000; while (osGetTime() * 64 / 3000 < end) { } }` with
  `u64 osGetTime(void)`. The division is an operator, the comparison is 64-bit against a `u32`: the `addu $s0, $zero, $zero` in the
  slot is the end's high half.
- two adjacent symbols 4 apart indexed by `i * 8` (`T[i]`, `T + 4`) are one table of `{ s32 start; s32 end; }`, read as
  `load(T[i].start, T[i].end - T[i].start)`, the result stored to its global and tested there.
- byte globals `u8`, by name, with literals; the outer loop `while (G == 0)`; a `for` over an array of 0x128-byte records.

From m2c's draft: `m2c_busy_wait_microseconds_u64` (decomp-repair, new) 9123 -> 2858, `stepped_record_loops` 1350,
`word_symbol_byte_offset` 600, `field_width` 0. Without the first the library had stopped at 4490. m2c's draft of the wait compares the
whole quotient with zero where the target compares the high half, so it is a wrong program, not only a different spelling.
