---
title: flag read off a passed object, and a two-test inline predicate
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 110-instruction N64 per-frame countdown rule: decrement an `s16`, restart the round at zero, and when it goes
negative ask a predicate before saving and advancing.

The draft (saved best 1175) named two flags by their own globals where the target reads them off the object the
branch then passes to calls (`addiu $sN, %lo(object); lw $v0, K($sN)`). Writing each as
`char *p = (char *)object; if (*(s32 *)(p + K) != 0 ...)` in its own block was exact from that draft; the calls can
keep naming the object. One site alone does not finish it. decomp-repair rule `flag_read_off_passed_object`.

A plain typed rewrite was exact too: a `static __inline__` predicate that sets `result = 0`, then `result = 1` under
`state->mode == 0 || is_mode_nine(state)`, where `is_mode_nine` is another inline
(`mode == 9 && is_free(state) != 0`), plus small pointer-taking inlines for the reload and tick blocks. The same
predicate written with two `return`s left the registers one value round (355 -> 0 with the result local).

Controlled: the two-return versus result-local comparison. Everything else is one function.
