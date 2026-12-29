---
title: double tanh whose exp step is a static inline helper
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

A 150-instruction N64 double hyperbolic tangent (Cody and Waite form, SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32), saved at
220 with register rows. Measured steps:

- one result variable for the exp result and the return value, and `result = H - K / (result + K);` in one statement
  (two statements, `result = result + K;` first, cost 25 to 30: the sum must be a temporary; rule
  `self_add_folded_into_next_update`);
- the exp step written as `static inline f64 expi(f64 y)` with its own locals: 135 to 110;
- the reduced argument in its own local `r` instead of assigning `y` again: 110 to 0.

Failed: the same split of locals with the step written in the body (135 at best). One function.
