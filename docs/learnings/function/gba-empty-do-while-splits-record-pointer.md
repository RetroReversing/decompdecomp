---
title: gba empty do while splits record pointer
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 214-instruction menu loop. The target keeps a fixed record's address in two registers at once: one hoisted out of the
loop for the direct accesses right after a call, one loaded from the pool for that call's argument and for the accesses
after an `if`.

The source change, and the measured result (the app's judge): `d = &REC; call(d); do { } while (0);` then the direct
`REC.member` accesses, then `d->member` from the `if` body on. Each removed alone from the matching source: the empty
`do {} while (0)` 4175, the direct prefix written through `d` 4175, an address local for a second record used by two
calls 2520, the callee's sign-extended return passed on as the next call's second argument 2935, three last stores
through a `static inline` setter 80.

Failed experiments that would otherwise be repeated: assigning the record pointer twice instead of the barrier (the
direct accesses still share one register, 1315-1595); `prove_chain --families all` on the m2c draft and on the 80 state
found no child.

What is controlled evidence and what is one function: one function. The reading that the loop-end note ends cse's block
there is an inference from GCC 2.7's `cse_end_of_basic_block`, not checked against this compiler's dumps.
