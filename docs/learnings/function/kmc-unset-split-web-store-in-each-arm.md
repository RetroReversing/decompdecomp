---
title: a store after an if/else reads a local only one arm set - store the compared zero in the other arm
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 65-instruction float leaf (a box widened by a movement vector, then two guarded quotients), KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2`. The saved best was 20: four register rows, all in the last `if`/`else`
(`lwc1 $f0; lwc1 $f2; div.s $f0, $f0, $f2; swc1 $f0` in the target, `$f2`/`$f0`/`$f14` in ours). The C there was
`v = 0.0f; if (d == 0.0f) { flag = 1; } else { u = a / b; } p->q = u;`: a search had split m2c's one local in two, so
the taken arm stored a `u` that nothing had set. It scored 20 as a wrong program.

The sign in the target: `mtc1 $zero, $f0; c.eq.s $f8, $f0`, the taken arm ends `j` to the shared `swc1 $f0` and never
writes `$f0`. The value stored there is the compare's own zero.

The source change: the store written in each arm, `{ flag = 1; p->q = 0.0f; } else { p->q = a / b; }`: 20 -> 0 at the
first compile (the app's judge). No second `mtc1` appears and one `swc1` is left behind the join, because both arms
store from the same register. The block just above has the same C and keeps two stores: there the zero is in `$f2` and
the quotient in `$f0`.

Failed: the two locals merged back into m2c's one, `v = 0.0f; if (..) .. else { v = a / b; } p->q = v;` (180); earlier
agents' `num`/`den`/`var` temporaries in the else arm (180).

One function. From m2c's one-local form the library already reaches 0 (`join_tail_arm_split`, 180 -> 0); from the split
form it takes decomp-repair rule `split_web_unset_arm_default_store` (20 -> 0). A compiler warning that a local "might
be used uninitialized" in a near-match is worth reading before its register rows.
