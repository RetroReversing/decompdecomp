---
title: sn281 -O0 audio stream setup: a 64-bit product over the rate
kind: function
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: 88 instructions with `move $fp, $sp`, arguments stored to the frame and every global reloaded: `sn-n64-281 -G0 -mips3 -O0 -mfp64` (the project's -O2 flags at -O0; the function's own profile now).

The source change, and the measured result before and after (scores, the judge used): m2c drafted `__udivdi3(MULT_HI(n, K), n * K, 0, rate)`, which does not link. `return (u64)((s64) n * K) / rate;` with plain statements (`D_800CDB04 = D_800CDAF8;`, `D_800CDB04++`) was exact at the first compile. KMC -O0 gives 1020 on the same C, gcc-2.8.1-pm 580. decomp-repair rule `m2c_mult_hi_pair_u64_divide` writes the operator (#8296; 2835 -> 1375 on the saved draft).

Failed experiments that would otherwise be repeated: the earlier notes' `gcc-2.7.2-kmc -O0 -fschedule-insns` probe; this compiler at -O0 was the one.

What is controlled evidence and what is one function: one function.
