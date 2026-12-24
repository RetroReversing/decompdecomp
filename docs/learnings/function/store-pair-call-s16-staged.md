---
title: A halfword pair stored and handed to a call was staged in s16 values (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

A HUD drawer that repeatedly did `p->x = A; p->y = B; queue(p);`, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64`. The target loads both source words as halfwords (`lhu` of each word's low half)
before the first `sh`, and the second `sh` is in the call's delay slot.

A typed rewrite with plain member stores scored 2195 (the second value is loaded after the first store). A
`static inline` setter taking `s16` (or `u16`) `x`, `y` and making the call was byte-identical, score 0, and is the
saved match. So was writing each run as a block with two `s16` locals before the stores, in either order
(decomp-repair rule `store_pair_call_staged`).

Failed: the same setter with `s32` parameters (2000, loads are `lw`).

Also in the same function: a four-case `switch` whose cases each set two record pointers and then test their own
field (`if (!screen->flag) return 0;`), with no `default`, gave the target's dispatch and shared tails at once.

This is one function; the rule is the controlled part (it makes no child on code without the shape).
