---
title: A fourth call argument that was only the third scratch register of a converted halfword triple
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -O2
evidence: verified
date: 2026-12-26
---

A 238-instruction line-of-sight test (KMC GCC 2.7.2, `-G0 -mips3 -mgp32 -mfp32 -O2`): two corners of a box in halfword
frame arrays, then nine times three halfwords converted to a float vector and a call `f(eye, pt, 0)` whose failure returns.
The target loads each triple as `lh $v0; lh $v1; lh $a3`, then `move $a2, $zero`, `mtc1`, `cvt.s.w`, `swc1`. The draft, and
every attempt after it, passed the third halfword as a fourth argument because `$a3` held it at the `jal`.

`$a3` was only the next free register: `$a0`-`$a2` are already set for the call and `$v0`/`$v1` hold the other two. As an
argument the value prefers `$a3` and its load comes out first, so the three `lh` are in another order. The sign that it is
no argument: the register is moved to the FPU (`mtc1 $a3`), and the value "passed" is always the last one converted, also
where the last conversion is of an average.

| edit | alone | together |
|---|---|---|
| saved best | 476 | |
| fourth argument and prototype parameter dropped | 36 | |
| `s16 sp[8]` used from index 1 -> index 0 | 506 | 0 |

The search had moved the array up one element (506 -> 476, `array_index_from_one`), a wrong step that paid while the
extra argument stood. A saved best whose stack offsets are all off by one element deserves that suspicion. Written from
the target with `s16 lo[3], hi[3]`, plain conversions and `return` guards the function was exact at the first compile.

decomp-repair rules: `converted_scratch_fourth_argument_dropped`, `frame_array_unused_first_element_dropped` (#6474).
Controlled: both steps are reproduced by the rules from the saved best. One function.
