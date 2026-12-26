---
title: One call whose first argument is moved again in every arm was written in every arm
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 222-instruction N64 menu input handler. Four arms of an `if`/`else if` chain each end `move $a0, $s3; j L; li $a1, K` and meet at
`L: jal; nop`, followed by a shared test of the result. m2c writes `v = K; goto L;` in each arm and one call `r = f(x, v);` at `L`;
that saved best stood at 745, with one `move $a0, $s3` in the `jal`'s slot.

The source has the call *and what follows it* in every arm, each with its own constant. GCC's cross-jumping merges the tails from the
end up to the `jal`; the argument moves above it stay, because the last one (`li $a1, K`) differs. Judged by the app's judge: the
typed rewrite 0 at the first compile. As edits of the saved best: calls in every arm 425, two stale call arguments of a `(void)`
callee dropped 460, both 0 (decomp-repair rule `goto_shared_argument_call_in_every_arm`).

What failed: the call in every arm but one shared tail after it (`next = f(id, K); goto moved;`) gives 105, two saved registers
exchanged throughout. Earlier agents' merged-call and goto forms gave 940 to 985.

Every score is from this one function; that cross-jumping stops at the first differing instruction is how the two forms compile here.
