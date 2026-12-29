---
title: Three 64-bit damage-flag functions written once from the target with one macro each (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Top Gear Rally 2 keeps a car's damage in a `u64`. Three long functions (404, 1550 and 1702 instructions) test one mask
after another, and m2c splits each test into two words (`(hi & 0) || (lo & 0x3F0)`), so the saved bests were 38310,
125560 and 62515. `addiu $v0, $zero, 0; and; bnez; and; beqz` with both halves loaded, zero half included, is one
`flags & 0x3F0ULL`. Typed records and one macro for the repeated block gave 785, 25792 and 15970 at the first
compiles, then 0. All scores are from the app's judge.

| function | last edits | score |
|---|---|---|
| limit lookup | `v = (e < v) ? e : v;` as `v = (v < e) ? v : e;` | 785 -> 0 |
| damage text screen | the polled flag word read as a member of a one-member record, not a scalar | 25792 -> 870 |
| damage text screen | the second column's `y = 15` set after the first column, not in its declaration | 870 -> 0 |
| apply damage | two constant stack arguments (`0xAF2020FF`, `0xFF`) as by-value colour unions | 15970 -> 10 |
| apply damage | `p &= ~old;` on the parameter as `fresh = ~old & p;` in its own local | 10 -> 0 |

- The record member matters because `memory_address` puts a member's constant address in a register, which cse then
  shares between tests on both sides of a call (`lui $s3; addiu $s3; lw $v0, 0($s3)`). A scalar's address stays in the load.
- The limit's ternary becomes one `MIN_EXPR`, and its first operand is computed first. Only the variable-first form
  keeps `lw $t0; andi $v1, $a1, 0xffff; slt $v0, $t0, $v1; bnel; move $v1, $t0`. `>` and `>=` forms scored 2400.
- `bc1tl L; xor $s2, $s2, $a0; xor $s3, $s3, $a1; L:` is plain `if (f == 0.0f) flags ^= MASK;`. The compiler puts the
  first half of the two-instruction 64-bit `xor` in the slot. Don't look for a source that splits it.
- What did not change the 15970: `u8`/`s16`/unprototyped last argument, block locals for the constants, a two-word
  struct by value, a whole-body inline helper. A matched caller of the same routine had the union in its prototype: look there first.

The segments of these functions are mapped at the wrong address. A function there can match only if its target has no
absolute `j`, and these three have none. Their strings and doubles can't be read at the mapped address, so they were
checked in the ROM by finding the block of strings by its spacing.

Library: the rules `running_limit_ternary_limit_first` and `masked_dword_parameter_fresh_local` (decomp-repair #8321)
make the first and last edits (785 -> 0 and 10 -> 0). `global_struct_wrap`, `initializer_placement` and
`constant_stack_words_union_by_value` already cover the others. The rules read the function's
body only: write a `#define`'s text out at its uses before trying them.
