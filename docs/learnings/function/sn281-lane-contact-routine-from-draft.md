---
title: A 2601-instruction f64 contact routine written from the target with one macro per surface (SN GCC 2.8.1, 74835 -> 0)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A pin-against-lane routine of an N64 bowling game: `c.le.d`/`c.lt.d` ladders, `trunc.w.d` into a table index, and the
same block repeated for three points of a record and for each wall. No draft compiled: m2c took the callees' f64
arguments (`mfc1 $a3; mfc1 $a2`, `sdc1 0x10($sp)`) for junk integers and pointers. The callees' matched C gave the
prototypes and the record, and the function was written once from the target's listing with its `ldc1` literals read
as doubles. Scores are the isolated judge's; the app recorded the match.

1. First compile, under the function's `-mfp64`: 74835, with nearly every register row an odd float register the
   target never uses. The same source under `-mfp32`: 25925.
2. The block after an `if (x >= 0) { if (x <= W) A else B } else C`, which B and C both reach but A does not, appears
   once in the target for two of the three points and twice for the third. It is written in both arms each time:
   cross-jumping merges the copies where it can. Written once, after an `else` that holds B and C: 25925; in both
   arms: 755, registers only.
3. `slot = (a.x * b.x + a.y * b.y + a.z * b.z + K + 1.5 - K) * 16.0;` with the dot product in a local of its own first:
   755 -> 165. In one expression the chain is one tied quantity and its first load takes `$f0`; the target has it in
   `$f2`/`$f4` and only the last `add.d` in `$f0`.
4. `f64 dy = top - p.y; f64 dz = p.z - K; if (dy < dz)` after `if (p.y < top)`, with `dz` first: 165 -> 0 at three sites
   (55 each). The target loads `p.y` into `$f4` and subtracts in place. `dy = p.y; dz = ..; dy = top - dy;` is exact too.

What did not work at step 4: one function-level `dx`/`dy` pair for every arm, 315; the length macro's test turned
round (`dz < dy`), 90.

The library: `temporary_hoist` offers step 3 one site at a time on a small function of the same shape (a chain from 755
was not run to its end: making every child of a function this large took over three minutes). Step 4 is
decomp-repair's rule `paired_difference_local_order` (165 -> 0 in one child).

One function: why the order of the two differences decides the registers was not read in the compiler's dumps, and is a
hypothesis (local-alloc's tie of the tested load to its own subtraction).
