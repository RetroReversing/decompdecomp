---
title: A skinned-model drawer is a two-pointer for over records, its list end taken past the header (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 191-instruction N64 function: transforms a counted list of vertices into a second buffer, then writes segment packets
and a display-list call. m2c's saved draft stood at 1015 with four stepped pointers in a `goto` loop (`s1 = out + 0xE`,
`s0 = list + 0x16` beside the two real ones). Written once from the target with records it was 0 at the first compile
(the app's judge): `end = &list->vtx[list->count]; for (v = list->vtx; v < end; v++, out++)`, the vertex's flag and colour
as members, each segment packet's first word before its second, and the closing call written in each arm.

Edits of the draft, from 1015: packet words in order 605, the call in each arm 740, the shared packet store in each arm
985, the callee's three arguments 1010, those four together 360; with the two reduced pointers folded and a real loop, 0.
The `goto` written as `do`/`while` alone 3750 (GCC then reduces the two extra pointers again and spills): fold them first.

The library's chain took the draft to 205 and stopped on one sum: the layout repair had typed the end as
`&p[p->n].m`, one record for header and elements. GCC adds the scaled count to the base first there; the target has
`sll; addiu 8; addu base`. `(T *) &p->m + p->n`, the same address, is 0.

Controlled: decomp-repair rule `counted_record_end_past_header` (#8107) makes 205 -> 0. The other steps are existing
families (`follower_cursor_fold`, `goto_draft_restructured`, `m2c_branch_arg_call_into_arms`).
