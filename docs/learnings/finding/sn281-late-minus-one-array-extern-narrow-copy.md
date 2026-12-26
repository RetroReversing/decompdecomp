---
title: Five small signs in SN GCC 2.8.1: a copied -1, a call argument loaded below stores, a narrow copy before a test, a quotient in its own parameter, an index formed before a call
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: five functions of one N64 game (413 to 533
instructions, saved bests 1375 to 5480), each written again from the target with typed records and matched in the app the
same day under the profile above. Every row is the matched source with that one thing undone.

The source change, and the measured result before and after (scores, the judge used): isolated judge for the single
edits, the app's judge for the final sources.

| Sign in the target | Source | score |
|---|---|---|
| `addiu $s3, $zero, -1` at the head of a `switch` arm, then `addu $v0, $s3, $zero; sb $v0, 0x4A(..)` | `index = -1;` stands below the store `g.b[slot] = -1;`, not above it | 1665 -> 0 (445 instructions, seven arms) |
| a pointer global loaded for a call after stores the inline helper made | `extern T *D[];` passed as `D[0]`, not `extern T *D;` | 840 -> 0 (413 instructions) |
| `addu $s2, $s4, $zero` just before `beq $s2, $v0`, a value held since the entry | `state = mode; if (state != 3)` with `mode` an `s32` and `state` an `s16` | 2530 -> 0 (533 instructions) |
| `mul.s $f0, $f0, $f2` then `div.s $f0, $f0, $f3` in one register, and a float to `u32` conversion on each path | an inline `divide(f32 a, f32 b)` that does `if (b != 0.0f) { a /= b; return a; } return a;`, called once in each arm | 4450 -> 0 (492 instructions) |
| `sll $s0, $v0, 16; jal INIT; sra $s0, $s0, 16` before a table is indexed | an inline function that copies its `s16` parameter into an `s32 index` before the call | 1085 -> 0 (533 instructions) |
| a table's fields loaded into `$a0`, `$a1` above five stores to another global | `extern const Row T[];`, and `T[i].f` at each read instead of a row pointer | 14156 -> 0 for the `const` (445 instructions) |

Why: with the local set first, cse knows its register holds -1 and stores it directly; set later, the two constants stay
apart until reload's own cse makes the second a copy, while the scheduler lifts the local's `addiu` to the block's head.
A scalar global's load may pass a store to a struct member, an array element's may not (true_dependence). A copy of the
same width is folded away and one of another width is not, and it takes references from the first local, which then loses
the first saved register.

Failed experiments that would otherwise be repeated: for the copy, `s32` 2530, `s8` 2700; for the quotient, a ternary on
`a / b` 4450, an inline returning `f32` 8535 on an earlier source; the arms' alpha returned by one inline
instead of stored in each arm, 1870 to 3810. In a sixth function (299 instructions, 2435 -> 110) only a stepped record
pointer and a global's hoisted address stay in each other's saved register; no spelling of the loop changed that.

What is controlled evidence and what is one function: each row is one function; the const table is also in
sn281-const-table-slots-and-shared-arm-work.md. The compiler's reasons are read from GCC's public source.

Library: decomp-repair rules `negative_local_set_after_member_stores` and `global_call_argument_load_after_stores`
(#6799). `param_copy_label_guard` and `inline_param_width` already make the fourth and fifth in one step;
`const_extern_read_table` takes the sixth to 1430. The narrow copy is on the repair list (1798266901-b80b).
