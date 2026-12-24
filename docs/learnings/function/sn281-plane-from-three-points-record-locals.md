---
title: A plane from three points: record locals for the doubles and loops with the test at the top
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
families: for_loop_test_at_top, flat_double_params_struct_by_value
---

What the function (or case) looked like and the exact compiler and flags:

A 101-instruction leaf: three points passed by value as records of three `f64`, two edge vectors and their cross
product kept in the frame as doubles, the plane stored as floats, then the corner of the unit box with the smallest
dot product found by three nested loops of two. The target tests each loop at its top (`slti; beqz`, `j` back) and uses
only even float registers, while the function's recorded profile was `-mfp64`.

The source change, and the measured result before and after (scores, the judge used):

A typed rewrite judged with `fast_judge.py`, applied with the app's `suggest` for this function only:
- record parameters and record locals `u`, `v`, `n`, plain `for` loops: 2545.
- each loop as `i = 0; while (1) { if (i >= 2) { break; } ...; i++; }`: 0. `for_loop_test_at_top` applied three times
  does the same (2070, 990, 0).

Failed experiments that would otherwise be repeated:

- `for (i = 0; ; i++) { if (i >= 2) { break; } ... }`: 2545, no better than the plain `for`.
- The nine frame doubles as scalar locals: 4714. `prove_chain.py --families all` (cap 200) stopped at 3114.
- Scalar `f64` parameters behind one unused `s32`: 5268; `flat_double_params_struct_by_value` takes that to 0.

What is controlled evidence and what is one function:

One function. A request on the repair list covers the scalar-to-record step for locals and for parameters with unused
words between the doubles.
