---
title: Stores to record members keep a pointer global in its register
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 119-instruction GBA sound voice set-up (agbcc `-mthumb-interwork -O2`) that reads one pointer global several times
between stores. The target loads it once (`ldr r3, =D; ldr r0, [r3]; mov r12, r0; .. add r0, r12`), keeps a zero in `r8`
for two stores, and ends one `if`/`else` in a shared `str r0, [r4, #0x10]`. The saved best (1320) stores through casts.

The source change (app's judge): a typed rewrite with records for the global, the voice and the sample scored 1755; the
sample data's address in one local and the last two-arm byte store as `v->f = r->on != 0 ? G->f : 0;` made it 0 (the
conditional alone undone: 245; the address alone undone: 1510).
As edits of the saved best: the global as an `extern`, every store a record member and the local holding 0 written as 0,
1075; the value both arms leave in a local stored at the end of each arm, 70; the older families, 0.

Failed: the global as an `extern` with the cast stores, 1385 to 1410; the member stores with the local zero kept, 1470;
the two narrow zero stores in the other order, 185.

One function. That a member store cannot change a scalar global in GCC 2.9's alias test is the explanation
`thumb_pointer_global_kept_across_member_stores` already records; it was not read in a dump here. decomp-repair #7907 extends that rule and
`arm_if_else_store_to_ternary`, and adds `thumb_arm_values_joined_member_store_into_arms`.
