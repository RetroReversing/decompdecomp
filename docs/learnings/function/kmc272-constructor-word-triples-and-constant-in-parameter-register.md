---
title: A constant the target keeps in the parameter's saved register, compared with a call's result (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

An object's constructor: two asset loads, two string copies, three 12-byte copies, a run of zero stores and a last call whose
result is compared (141 instructions, an N64 game). The saved best scored 235 and was the wrong program: it compared the
last call's result with the parameter (`f(..) != (s32) arg0`), because `$s2` holds the parameter for most of the
function. The target has written `addiu $s2, $zero, 1` before the zero stores, uses it for one store and then
in `bne $v0, $s2`: the comparison is with 1.

The source changes and their scores (app's judge, standalone):

- `!= 1` alone: 450; the three copies (`lw; lw; lw; sw; sw; sw`) as record assignments alone: 410; both: 90;
- then the `do { } while (0)` fence round four stores opened: 30;
- then the store of 1 moved below its two zero neighbours: 0.

So a low score did not mean the right program: before tuning a near-match, check in the target's code that every compared
register still holds what the C says it does.

decomp-repair rule `member_word_triple_copies_saved_constant_compare` makes the first two steps as one child (235 -> 90); the
existing families `explicit_loop_backedge` and `independent_statement_swap` (twice) take it to 0.
One function; the scores of the single edits are controlled.
