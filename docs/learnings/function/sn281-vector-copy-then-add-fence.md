---
title: a ray's two end points are a vector copy then three +=, with one fence on the copied third component (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 112-instruction N64 bounds test on doubles
that builds two points from a position and a direction. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp32` (per function; the address range's own profile scored the old source 1295). The target stores a
copy of the start point into each result vector before adding the scaled direction.

The source change, and the measured result before and after (scores, the judge used), exact judge under that profile:
saved best 745. `v[0] = v[6] + dir * k` (three per point) written `v[0] = v[6]; ... v[0] += dir * k;`: 160. With the
whole-body `if (!(a > b)) { ... } return x;` written `if (a > b) { return 0; } ...` and the parameter-copy scaffolding
gone: 75 (the older fences still in). With those two fences gone and one `do { } while (0)` around the copy of the third
component (`do { v[2] = v[8]; } while (0);`, or `a.z = c.z` in the record form): 0.

Failed experiments that would otherwise be repeated: the vector copies as struct assignments (`a = c;`, 2270) or a
copy macro fenced as a whole (630) are worse; static inline scaled-add helpers 1200; `-mfp64` 1010; SN GCC 2.7.2 with
as 0004 615. Without the fence the constants and the third component swap `$f2`/`$f4` (80): local-alloc ranks the
constant (4 refs over 24 insns) above the value (6 refs over 39).

What is controlled evidence and what is one function: one function. decomp-repair rule
`vector_sum_copied_then_added` writes the first step.
