---
title: An IDO float switch can return through one f32 local
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 95-instruction N64 motion helper selects a binary64 multiplier with an
unsigned halfword argument. The target homes the incoming argument in the
switch bounds branch delay slot. Each case rounds the result to binary32 in
the secondary return register, then moves it to the primary return register
in the return delay slot.

A source draft with a word-sized selector, direct case returns, and the
wrong fallback multiplier scored 7100. The linked caller loads the selector
with `lhu`, and the target switch masks it to 16 bits. Its bounds-failure
branch identifies a separate binary64 constant load for the default. With
that ABI and fallback corrected, assigning every arm to one `f32` local,
then returning that local after the switch, scored 0. The same source shape
matched when it used either the existing constant-pool symbols or the
verified binary64 literals.

The same shared local typed as `f64` scored 2105. It kept the per-case
rounding operation but omitted the return register move, changing the case
addresses in the linked jump table. Direct case returns scored 7000 under
the active profile. The `-g` diagnostic improved that direct form to 2385,
but kept the return differences. This comparison holds the switch cases
and floating-point conversion order steady within one target.
