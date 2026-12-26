---
title: IDO 5.3 allocates a different temporary after an unsigned halfword input cast
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-26
---

Two cyclic-coordinate updates shift a signed halfword left by five at both
possible loop exits and store the narrowed result. The target uses the same
temporary for both shifts and the store. IDO allocated that temporary one
register earlier in the near-match, with every other instruction matching.

One saved candidate scored 2940 under IDO 7.1 MIPS II and 35 under IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`. The existing
`local_weight_ladder` repair put the positive period reload in a one-shot
block and scored 15. Casting the input of both shifts to `u16` gave 0 and
the app applied that compiler profile. The cast preserves the low 16 bits
of the signed halfword assignment. The shifted unsigned halfword fits a
signed word after promotion.

On the other update, keeping the period in a word reduced a score of 40
to 20 at the same profile. Applying both input casts there also gave 0
in the app. Neither function needed to change its wrap logic. The new
`paired_halfword_shift_unsigned_input` rule generated both accepted
forms from their near-misses.

Widening the first update's result local, moving the shift after the
conditional, casting the shift result to `s16`, and casting the input to
`u32` each stayed at 15. Adding `-g3` to the 15-point source scored 310. These controls isolate the explicit unsigned halfword cast
at the shift inputs. They leave the compiler pass that assigns the register
undetermined.
