---
title: kmc mission clock timer pointer and borrow
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: controlled
date: 2026-12-26
---

A 146-instruction clock over three halfword globals (minutes, seconds, a tick), counted down in one mode and up in
the other. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`; m2c's draft 3860, the typed source 0. Each edit was undone
alone in the match and judged with the app's judge:

- The tick: `{ s32 x = (f() & 1) + 2; s16 *p = &G; *p -= x; if (*p <= 0) { *p = K; } }`. m2c's
  `t = G - ((f() & 1) + 2); G = t; if ((t << 16) <= 0) { G = K; }` is 2210: GCC folds the 2 into the tick's own sum. With
  `p` set before the call its address takes a saved register (265 with the edit below). The target shows the order:
  `jal f; lui $a0; addiu $a0; lhu $v1, 0($a0)`, then `sll $v1, $v1, 16; bgtz $v1` on the stored value.
- The borrow: `s16 *q = &G; if (*q > 0 && H <= 0) { H = 59; (*q)--; }`. With `*q -= 1;` 215: the stepped value is made
  beside its store, where the target has `addiu $v1, $v1, -1` in the delay slot of the test above. By name 735.
- Both parts zero: a `static inline u8` predicate, `if (A == 0 && B == 0) { return 1; } return 0;`. m2c's local flag masked
  with `0xFF` is 410 (`bnez; move $v0, $zero; bnez; move $v0, $zero; li $v0, 1; andi $v0, $v0, 0xFF`).

decomp-repair (#6781): `m2c_halfword_timer_step_and_limit_pointer`, `tested_global_halfword_step_through_pointer`,
`halfword_pointer_compound_unit_step`, `m2c_nested_pair_flag_byte_predicate`; with the older `block_held_pointer` the draft
goes 3860 -> 1650 -> 915 -> 410 -> 0. Dead end: grouping the neighbouring globals into one record
(`neighbour_globals_as_record`) is the better first step (1440), but its shared base register keeps the borrow at 525.
