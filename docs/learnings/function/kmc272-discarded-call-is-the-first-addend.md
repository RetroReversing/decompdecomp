---
title: A discarded call's result is the plain addend beside a narrowed one (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 56-instruction N64 script handler (`-G0 -mips3 -mgp32 -mfp32 -O2`). Both arms of an `if` run `jal g; nop; .. jal f;
move $s0, $v0; sll 16; sra 16; (times 6 or 5); addu $s0, $s0, $v1; sw $s0`. The delay slot of `jal f` saves the result of
`g`, but the saved best (290) read it as `f`'s: `g(); r = f(a, 3); v = r + (s16) r * 6;`.

Exact (0 in the app's judge): `p[27] = g() + (s16) f(a, 3) * 6;` in each arm, with the unused copy of the parameter
dropped. The call edit alone 105, the copy alone 421.

Failed (isolated judge): the first result in a local that both arms set, `t = g(); t += (s16) f(a, 3) * 6;`, 650: the
`move` then comes before the second call's arguments and the store goes into the next call's slot. One local for both
values in turn, 883 and 888.

Repair: decomp-repair rule `call_slot_prior_result_store` takes a doubled read since #6443, 290 -> 105 in one child, then
`mirror_local_drop` 0.
