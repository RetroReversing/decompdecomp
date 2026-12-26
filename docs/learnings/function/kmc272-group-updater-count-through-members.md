---
title: A group updater: the count through the group pointer, a division by the global just set, member stores
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 282-instruction N64 updater for a group of actors: loops `for (i = 0; i < group->info->count; i++)`, then a fade-out start. Signs in
the target: `div; bnez; break 7; ..; break 6` for a division by 12; `lw $v0, 0($s4)` where ours has `0xA4($s1)`; the clear of a scalar
global (`lui $at; sw $zero`) between the count's load and its `beqz`.

Steps from the saved best, app's judge:

| edit | score |
|---|---|
| (saved best) | 3460 |
| the word at `arg0 + 0xA4` read through the local that holds `arg0 + 0xA4` | 2109 |
| `G = 12; step = x / G;` for `step = x / 12` | 154 |
| two chained cast stores as two stores of record members | 134 |
| the flag, the pointer and the count as members, the clear above a `for`, the call loop by its counter | 0 |

decomp-repair rules `parameter_offset_read_through_base_local`, `constant_quotient_by_global_just_set`,
`chained_field_stores_as_two_record_stores`, `counted_guard_loop_through_record_members`. A typed rewrite gave 670 at the first compile;
then `(s32) f + p->x` for `p->x += (s32) f` 640, the count as a record's member 580, and a list head as a record's member 0: read as
a scalar pointer global, its load went above two member stores.

What failed: the last step's parts alone are no better (the `for` alone 580, the clear above the guard 554, member stores alone 134).

That a member access and a scalar global do not depend on each other in the scheduler is read from these results, not from a dump.
One function.
