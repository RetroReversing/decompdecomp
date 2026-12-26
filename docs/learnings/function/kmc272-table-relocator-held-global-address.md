---
title: A global stored through a held address and loaded again by name needs a pointer local, not volatile (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 function of 59 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`: it stores a call's result to a word
global, stores two addresses made from it, and adds the global to each entry of the table in a loop. The target builds
the global's address in `$a2` for the store (`lui; addiu %lo; sw $v0, 0($a2)`), loads the global by name in the very
next instructions, reads it through `$a2` inside the loop and by name in the loop's test.

The source change, and the measured result before and after (scores, the judge used):

The saved best (325) had a `volatile` global with a volatile cast on the store. fast_judge (the app's judge), then the app:

| edit, each on top of the one before | score |
|---|---|
| `p = &G; *p = E;` after the call, no `volatile` anywhere | 565 |
| the loop's `*a += G;` as `*a = *p + *a;` (the global loaded first) | 60 |
| `a = E; H = a;` as `H = E; a = H;` (the walked pointer read from the global it was stored to) | 0 |

The store through the pointer is not known to be a store to G, so the read by name loads it again. The last edit
leaves the same instructions but starts the pointer's life after the store: `$a0` and `$a1` change places in every row.
decomp-repair rules `stored_global_held_address_reloaded` (325 -> 60) and `stored_local_set_from_global` (60 -> 0), #6459.

Failed experiments that would otherwise be repeated:

- The pointer set in its declaration, above the call: a saved register and a larger frame (901).
- The natural `G = f(); H = G->e; ...` with a record type and no pointer: no reload after the store (1260).
- `*a += *p`: 65 at the second step, 10 at the end (the two loads the other way round).
- At 60: the steps' order, a `for`, `*a++`, `i = 0` earlier, `H = a = E;`: identical instructions.

What is controlled evidence and what is one function:

One function. Each edit's effect was measured on it alone; the reason for the reload is read from the output, not from a
cse dump.
