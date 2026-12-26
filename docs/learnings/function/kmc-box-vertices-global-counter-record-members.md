---
title: A vertex run that counts each vertex in a global: halfword reads and writes are record members (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 108-instruction N64 leaf, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`: it fills the eight vertices of a box from six
halfwords (`lhu`, `sh`) and counts them in a word global. The target has the counter's stores in three groups
(`addiu $v1, $a0, 1; lui $at; sw $v1`, three times in a row after the third vertex, three in the seventh, two in the eighth),
and each vertex's third halfword is stored below its constants. m2c and the saved best copied that order as it stood.

**The source change, measured with `fast_judge.py` and confirmed by the app (0).** Saved best 5545, m2c's draft 10695.
The source is eight times `v->pos[0] = in->x0; v->pos[1] = in->y0; v->pos[2] = in->z1; v->flag = 0; v->uv[0] = 0;
v->uv[1] = 0x3E0; count++; v++;` with both the vertex and the box a record. The groups are the scheduler's work.

| source | score |
|---|---|
| vertices a record, box a `u16 *`, one `count++` a vertex | 5055 |
| the same, the third halfword stored after the constants (the target's order) | 2640 |
| the same as the first, the count between the first and second halfword | 1220 |
| box a record, the third halfword after the constants | 1500 |
| box a record, `count++` before `x` or between `x` and `z` | 340 to 400 |
| box a record, `count++` anywhere after the third halfword | 0 |
| the last with a pointer local for each vertex, as m2c has it | 7000 |
| the last with the vertices written through `*(s16 *)((s8 *)v + 6)` | 12115 |

**Why (read off the compiler's known alias rule, not traced here).** GCC 2.7.2's scheduler lets a store to a scalar global
pass a memory reference marked as in a struct, and not one through a plain pointer. So the grouped stores say that both
the reads and the writes around them are members. A run of stores to one global with nothing between them can't be the
source either: flow.c deletes a store that the next one overwrites, and only the last would be left.

**What did not help:** moving the count within the vertex while the box was a `u16 *` (best 1220, and 970 with a place of its
own for each vertex): the symptom moves, the cause is the type of the reads.

**The saved best was also another program:** it read `in[4]` where the target reads offset 4 (`in[2]`), and left out one count.

**Repairs:** decomp-repair #6975. `record_run_counter_step_each` takes m2c's draft to 0 in one child (10695 -> 0);
`halfword_parameter_reads_as_record_beside_counter` closes the `u16 *` form (5055 -> 0). One function so far.
