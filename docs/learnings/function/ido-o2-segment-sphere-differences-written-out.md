---
title: IDO -O2 segment-against-sphere test: differences and quadratic roots written out where they are read
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 188-instruction N64 function (flags above) that tests a segment (six floats) against a sphere (four floats) and stores the
hit's parameter through a pointer. A frame of 0x70 with `swc1 $f2, 0x30($sp)` and a never-read `swc1 $f12, 0x2C($sp)`, three
`sub.s` into `$f16`, `$f18`, `$f2`, two square root calls compared with the radius, then `4.0f * a * c` and two `div.s`. The
saved best stood at 2224 after 86 attempts, all on search scaffolding.

The source change, and the measured result before and after (scores, the judge used):

Typed by hand from the target (`fast_judge.py`, then the app): 3155 at the first compile with locals `dx, dy, dz` and
`ex, ey, ez`. The one change that mattered: no locals for them. `a = (bx - ax) * (bx - ax) + ..;`,
`b = 2.0f * ((bx - ax) * (ax - cx) + ..);`, `c = (ax - cx) * (ax - cx) + .. - r * r;` and the same sum again as the square
root's argument: 63, then 5 without the unused locals, then 0 with `in1 = 0; in2 = 0;` after the last square root call.
The words at 0x30 and 0x2C are uopt's homes for shared expressions, below every local's; as locals the first three
differences took `$f0`, `$f2`, `$f16` and spilled.

From m2c's draft, by the library alone: 6043 -> 3297 (`ido_segment_sphere_differences_written_out`) -> 3157
(`ido_quadratic_roots_written_out`) -> 2952 (`byte_callee_result_word_local_masked_return`) -> 919 (`disjoint_local_merge`) -> 244
(`shared_return_tail`) -> 0 (`returned_flag`). The three rules are decomp-repair #5610. That draft needs the square root wrapper's
real prototype, `f32 f(f32)`: its matched C is `void f(void) { sqrtf(); }`, and with that m2c drops every argument and result
(7567, where the library stops at 5202).

Failed experiments that would otherwise be repeated:

- With the locals kept: `b` in seven spellings, a `len` local or not, the flag's zero in three places, the result as `u8`, were
  all 2739 or worse, but `2.0f * dx * ex + ..` 1187, a wrong shape that happens to spill `dz`.
- Only the second three differences written out: 4813; only the first three: 1089.
- The squared length kept in a local with everything else right: 913.
- `ido-5.3` scores as 7.1 does (3155), `ido-7.1-ncc` far worse (6830).
- A callee returning `u8` declared `s32`: 10 (`move $v1, $v0` for the target's `move $a0, $v0`).
- The quadratic's four temporaries (`b * b`, `4.0f * a * c`, `-b`, `2.0f * a`) change no instruction, only the frame (45).

What is controlled evidence and what is one function:

Each number is one edit undone on the exact source, or one step of the chain, on this one function. That uopt gives
shared expressions homes below the declared locals is seen here and in other entries; the reason for the register order
(the locals' longer live ranges) is a hypothesis.
