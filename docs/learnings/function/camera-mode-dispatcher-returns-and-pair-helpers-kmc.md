---
title: a 1586-instruction camera mode dispatcher, an `||` before a return written as two returns, a saved base address lost to it, and frame float pairs set and scaled through inline helpers
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: the third routine of the camera file in camera-pair-one-record-siblings-inline-helpers-kmc.md. A chain of about
ten tests on the bits of one halfword (`lhu $a0, 0($s0)`, then `andi`/`beqz` per bit), arms that end in the same call, two frame floats passed by
address to a turning callee. The saved best (59800) was m2c's draft.

The source (app's judge, 0): typed from the matched siblings' record and `static inline` helpers. The hand steps, standalone judge: first
compile 17192; the closing helper called at the end of every arm that does not return, not once after the chain, with the frame count
worked out in place, 11782; helper and store order work, 8587; one call written whole per arm, 2105; two returns for the `||`, 1375.

Each figure below is the finished source with that one thing undone:
- `f(k, &v[0], &v[1])` written in both arms with 70.0f and -70.0f, not once with a `?:`: 6667.
- `v[0] *= K; v[1] *= K;` (K a double expression) through an inline taking the two addresses, after the pair setter: 1185 written out. The other
  place that scales the pair is written out: 170 with the inline there. The target decides per site (where `addiu $a1, $sp, N` stands).
- `if (!(m & 8)) { f(); return; } if (o == g()) { f(); return; }`, not `if (!(m & 8) || o == g()) { f(); return; }`: 730. The arms are joined again
  either way. With the `||` the halfword's address went to `$v1` and the read after the call named its global
  (`lui; lw %lo(D)`); with two returns the address stays in `$s0` and the read is `lw $v1, 0x198($s0)`.
- The five stores of one block: 555 in the order of the similar block beside it.
- `v[0] = a - b; v[1] = c - d;`, two sites, two answers: a setter taking the two addresses at one (495 written out), two locals set first
  at the other (475 written out). At the first site two locals are not enough.

No difference in the bytes: `(m & A) && (m & B)` or one masked word compare; the two locals in their own block or in the function's.

Tried for the `$s0` base without effect: inline predicates for the bit tests, an inline that returns the record or compares it, casts,
early returns for the whole chain, other start addresses of the record. Starting the record at its first used member is worse (2105 to 3685).

Why the `||` matters (hypothesis): cse follows at most ten jumps on one path (`PATHLENGTH` in cse.c). The dumps of the `||` version show cse1
making the read base plus offset and cse2, whose path still reached the base's set, folding it back to the constant address. The extra
branch would put the set out of cse2's reach. The matching version was not dumped.

Library, from each of those sources: `ternary_call_arms` (6667), `or_arm_split` (730), `stack_address_temporary` (170) and
`independent_statement_swap` then `identical_statement_comove` (555, 140, 0) already reach 0. Nothing reached 0 on the other three. New rules, merged in
decomp-repair #7450: `frame_float_pair_scale_inline` (1185), `frame_float_pair_inline_setter` (495), `frame_float_pair_difference_locals` (475), each
to 0. On the repair list: 1798323046-82df (the draft to the siblings' record and helpers, third function for 1798320680-e1df).

The figures are controlled (one aspect undone from the exact source). Which source shape the pair helpers had is not known, only that these
give the bytes.
