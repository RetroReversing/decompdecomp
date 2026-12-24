---
title: SN GCC 2.8.1: a global read as an array element stays behind struct member stores
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 129-instruction N64 function whose prologue stores two halfword members through its pointer parameter and then
reads two `u16` globals, before a counted loop. SN GCC 2.8.1 (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`). The target keeps the stores ahead of the loads.

Measured with the app's judge, on a typed rewrite whose loop body already matched:

- `p->busy = 1; p->frame = 0; slot = D_scalar;` with `extern u16 D_scalar;`: 1280. The global load is scheduled above
  the stores and the prologue's saves and address setups come out in another order.
- the global declared `extern u16 D[];` and read `D[0]`: 0.
- the stores written through raw casts, `*(s16 *)((u8 *)p + 0x2FA) = 1;`, the global left a scalar: also 0.

The same function needed two other steps first: the loop as `while (1) { if (i >= 10) break; ... }` (the target tests
at the top and jumps back), and the shifted mask as an `s16` tested `< 0`. Its range's compiler was KMC GCC 2.7.2; the
match is under SN GCC 2.8.1, applied per function.

Library path: from the first typed rewrite (scalar globals, `for` loop) `prove_chain.py --families all` reaches it by
itself, `scalar_global_record_read` then `counted_for_head_test_endless` (1720 -> 440 -> 0). No new repair was needed.

Controlled: each of the two spellings was measured alone. That the scheduler treats a struct member through a varying
address and a fixed scalar as not conflicting (`sched.c` `true_dependence`) is a hypothesis here, not read from this
compiler's source. One function.
