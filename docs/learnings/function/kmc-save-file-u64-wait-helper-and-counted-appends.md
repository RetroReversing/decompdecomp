---
title: A 64-bit clock wait is an inlined millisecond helper, and a 0x20-byte frame hole is a counter's n++
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

Three functions of one N64 save file (EEPROM read, write and the wait helper; 194, 181 and 106 instructions), KMC GCC
2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. m2c's drafts were at 23578, 21077 and 18353, the saved bests at 7099, 8085 and 8686.
They wait on the clock in a loop of `sll`, `srl`, `sltu`, `subu` and `or` (a 64-bit product by 1000000) with a `jal` to the 64-bit
division and a two-branch comparison, fill a 32-byte record in the frame, compare its checksum, and store three to
five constants to every other halfword of a table before a call.

The source change, all judged 0 by the app:

- The wait is `static inline void wait_ms(s32 ms) { u64 start = div(osGetTime() * 1000000ULL, rate); ms *= 1000; while (start + ms >
  div(osGetTime() * 1000000ULL, rate)) { } }`, called with 15. The helper also stands in the file by itself, where the product
  written into the loop scores 50 and the in-place `ms *= 1000` after the first read 0.
- The constants are appended through a counter, `s16 n; n = 0;` at the function's top, `T[n++].id = 0x355; ...; f(n, 0, 0);`.
  GCC folds every subscript and passes the literal 5, but the stale pseudos of the five `n++` take 0x20 bytes of frame,
  and in one of the two functions the counter's `move $s7, $zero` stays though nothing reads `$s7`.
- `if (!valid(p))`, `static inline u8 valid(Save *s)` with two returns: `move $v0, $zero; li $v0, 1; andi $v0, $v0, 0xff; bnez`.
- The record is read through a pointer local set at the top (`$s4`) and copied whole, `*arg1 = buf;`.

Failed, or right for the wrong reason:

- An unused second 32-byte record fills the same frame hole and gave 0 on the first function (with the wait as a macro in
  a `do { } while (0)` round a local 15000). On the second function that wait left 640, and the hole and the `$s7` row showed
  the counter. An unused local that is exactly the size of the hole is a sign of a missing expression, not a source.
- The wait with the literal in the loop 2664, with a local and no macro 75, with the macro 640, with the helper 0 (181 instructions).
- `n = 0` set later than the top: 160 before the `if`, 215 inside it, 22 in the arm (194 instructions).

From the drafts the library now gets to 0 by itself (decomp-repair #7037: `m2c_busy_wait_usec_u64_product`,
`m2c_filled_frame_words_copied_whole`, `masked_equal_flag_u8_inline_predicate`, `m2c_constant_entries_appended_by_count`,
`m2c_guard_set_goto_end_else_arm`): 23578 -> 4463 -> 3141 -> 937 -> 537 -> 515 -> 95 -> 0 with
`s16_web_widened_with_raw_callee_prototypes` second and `arm_identical_tail_sink` last; 21077 -> 1586 -> 611 -> 556 -> 150 -> 0 with
`passed_frame_object` and `m2c_refinement` last; 18353 -> 0 in one step.

The scores are controlled (one edit at a time on the finished sources). That the frame hole comes from stale pseudos of the
folded `n++` is a hypothesis: it was measured, not read in reload's dump.
