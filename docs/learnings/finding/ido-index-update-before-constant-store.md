---
title: IDO 5.3 schedules part of a local index update ahead of a constant store
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 29-instruction N64 state initializer reads a base index from a nested record and adds
a scaled parameter. It then writes the result twice and initializes other fields to
constants. The target computes the parameter's shift before the first constant store
but completes the index addition after that store.

Under the active IDO 5.3 MIPS I profile, the saved candidate scored 20 with the initial
constant store appearing in the source between the base-index load and the local update.
Move the update above the store, leaving the pure read and all published stores in
their original order:

```c
index = state->entry->base;
index += slot << 5;
state->count = 0x30;
state->current = index;
```

The compiler emitted the target order with the shift above the store and the addition
below it. The app confirmed linked score 0 at the same profile. The existing
`store_run_order` repair produced the exact source. The comparison covers one function.
