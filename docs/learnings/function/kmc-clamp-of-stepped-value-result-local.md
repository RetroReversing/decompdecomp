---
title: A clamp of a stepped value: the value stepped in place, the arms' result in the other local (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 79-instruction N64 resource loader (`-G0 -mips3 -mgp32 -mfp32 -O2`). A call's size is lowered by a constant, limited
by a rounded-up field, then passed to an allocator. The target steps the size in its own saved register
(`addu $s0, $s0, $v0; sltu $v0, $v1, $s0`), works both arms out in `$v0` (`move $v0, $s0` or `addiu $v0, $zero, -2; and`),
and copies the result back once after the join: `move $s0, $v0; jal; move $a0, $s0`.

m2c's draft has the two locals the wrong way round, `t = v - 0x8000; if (x >= t) { v = t; } else { v = (x + 1) & ~1; } f(v);`
(120). The source is `v -= 0x8000; if (x >= v) t = v; else t = (x + 1) & ~1; v = t; f(v);`: 0 in the app's judge.

The saved best (30) had declared the allocator's one argument `volatile long long`, which forces a copy before the call.
That is a wrong prototype and a dead end: with the right clamp it scores 105, and no library family improved the 30.
Sign to look for: a `volatile` or 64-bit argument in the prototype of a callee that takes a word.

Failed experiments (isolated judge): the same clamp as `v = (x >= v) ? v : E;`, with the test turned round (`?:` or
`if`/`else`), or assigned inside the call's argument: 470 each (the branch is inverted, `beqz` for `bnez`). Merging `t`
into `v` altogether, by an earlier worker: 505.

Repair: decomp-repair rule `stepped_copy_clamp_result_local` (#6384) makes both edits in one child, 30 -> 0 and 120 -> 0.
Verified on this one function; the scores of the halves (120, 105) are controlled on the same source.
