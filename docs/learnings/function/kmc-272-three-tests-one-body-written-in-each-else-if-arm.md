---
title: Three alternatives that share one body are an else-if chain with the body in every arm (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Two N64 twins of 223 instructions (`func_80065114`, `func_80065490`), a recursive wall sweep with ten parameters, under
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. Three tests `n == -1 && dot < 0.0f && hit(.., &a, &b, ..)` lead to one body that
passes `&a, &b` on. Sign in the target: each of the three arms sets the same saved registers to the frame addresses
(`addiu $s4, $sp, 0x38; move $a3, $s4; addiu $s1, $sp, 0x28`) and the shared body reads them (`move $a2, $s4`).

The source change, and the measured result before and after (scores, the judge used):

m2c writes the first two tests negated and joined, with `goto block_9` into an `else` arm; the saved best was 2070.
Rewritten once from the target with typed records, as `if (A) { BODY } else if (B) { BODY } else if (C) { BODY }`, and the smaller
frame record declared first, it judged 0 at the second compile, and in the app; the twin is the same C with its three callees changed.
cse carries the addresses from each test into its own copy of the body, over the call, so they take saved registers;
cross-jumping then merges the three equal copies.

From the old best by edits, cumulative: the chain 3815, the two frame arrays in the other order 895, `if ((hit == 0) && (n < 3))` in
place of `v = hit == 0; if (v & (n < 3))` 290, the `do { } while (0)` fences opened 0.

Failed experiments that would otherwise be repeated:

- The same three tests joined with `||` in front of one body: 3850. The addresses are computed again in the body, `$s1` and `$s4`
  go to other values, and two stack parameters move into saved registers. (The frame records were also in the wrong order there.)

What is controlled evidence and what is one function:

Both twins judged exact with the one source shape. The edits are one judge, one step at a time, in one order. The decomp-repair rule
`m2c_failed_test_ladder_shared_body_else_if_chain` makes the first three as one child (2070 -> 290 on both), then `fence_strip`.
