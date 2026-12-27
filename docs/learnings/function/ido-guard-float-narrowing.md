---
title: IDO narrows a double before the guard and scales a field in place
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 57-instruction N64 state update uses a signed halfword to select a branch.
The target loads a double before the selection and narrows it to single
precision in the integer branch's delay slot. When the high branch calls a
helper, it promotes that single-precision value back to double. After the
call, it reloads the halfword, decrements it, and scales a separate double
field by one half.

The saved C scored 720. Binding the narrowed value to an `f32` local before
the guard and keeping the promotion at the call scored 65. With the same
narrowing, calculating the scaled result in a local before decrementing
the halfword scored 45. Decrementing the actual halfword field and then
writing the double update as `state->scale *= 0.5;` scored zero. A conditional
expression for the later magnitude test, a split assignment, and an early
return all held the zero score. The app verified the match under the
original profile.

These controls isolate the narrowing placement and scale update for this
function. The target executes the conversion even on paths that skip the
call. Check that placement before moving a floating-point conversion out
of an arm, since it can affect floating-point exceptions.
