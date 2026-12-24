---
title: sn281 two step pointer outranks loop counter
kind: finding
compiler: sn-n64-281
evidence: observation
date: 2026-12-24
---

A 133-instruction N64 vertex walk (three nested loops over records and an index table), `sn-n64-281 -G0 -mips3 -O2
-mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. Only register rows were left: the vertex base was in `$t2` where the
target keeps it in `$a3`, and the inner counter and two other values shifted with it.

The base pointer had 14 references over 75 instructions (global.c priority 0.56), below the inner loop counter (0.76).
Declaring it from the member and adding the offset in a later statement, `V *v = o->verts; ... v += o->bases[i];`,
sets the pseudo twice and it is allocated first: 125 -> 10 (app's judge). One statement, in any spelling
(`a + b`, `&a[b]`), stays at 125. The last rows were two `addu` operand orders, closed by writing `&v[n]` and
`&o->meshes[i]` as integer sums with the index first: 10 -> 5 -> 0.

Two other steps of the same match: a triangle count declared `u16` is widened again before every loop test
(`s32 num = (u16)(count / 3)` is the target's, 950 -> 125 with the pointer already written as one sum).

Rules (decomp-repair #5272): `pointer_sum_initializer_two_steps`, `local_element_address_integer_sum`,
`initialized_narrow_index_local_widen`. One function, not a controlled experiment.
