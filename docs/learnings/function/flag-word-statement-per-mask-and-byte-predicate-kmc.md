---
title: KMC GCC flag word changed one mask per statement and tested through a byte predicate
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A 62-instruction N64 setter that sets one flag of a global word, clears four, and tests a fifth. The target loads the
word once and stores it once, so a draft writes one expression, `G = t & ~1 & ~0x4000 & 0xFFFBFFFF & ~8;`; the source has
one `&=` statement a flag, which cse joins into the same single load and store.

Judged from the saved best (1737): the statements alone 1162; the test through `static inline u8` predicate alone 605;
both 30; a `u8` second parameter instead of `s32` masked with `0xFF` 0 (alone it is worse, 1747).

The predicate's sign is `bnez x, L; li $v0, 1; move $v0, $zero; L: andi $v0, $v0, 0xFF; beqz $v0`. The function just after
this one in the file has the same inline helper on the same global: its matched C gave both edits at once.

decomp-repair: `m2c_global_flag_or_and_chain_compound_statements` and two more sites in `masked_flag_u8_inline_predicate`,
then the shipped `narrow_parameter_web_widening`.
