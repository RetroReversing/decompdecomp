---
title: Zero and a global float kept across a join are case-block locals (KMC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 786-instruction state machine (a `switch` on a HUD state with seven cases). One case has the shape
`if (flag == 0) { x -= scale; clamp x to 0.0f } else { ...; break; } if (x == 0.0f) { ... } ...`.

The target loads `0.0f` once (`mtc1 $zero,$f4`) and the global scale once, and uses both registers again after the
join (the compare, the zero stores as `swc1 $f4`, a later `+= scale`). Written with literals and the global, the
compiler loads both again.

The change: two locals declared in the case block, `f32 min; f32 step;`, with `step = gScale; x -= step; min = 0.0f;
if (x <= min) x = min;` in the first arm, then `x == min`, `y = min` and `y += step` after the join. Judge scores
(the app's compiler, isolated judge) from the typed rewrite: 775; `min` alone 250; with `step` as well 0.

Failed: a `min` set at the case's top takes a saved register (`$f20`); using `step` in the other arm and for the
first accumulation as well scored 40; a ternary clamp 1035, `do {} while (0)` round the clamp 855.

One function; why cse does not carry the values over the join by itself is not confirmed in the compiler source.
