---
title: A list head loaded into `$a0` and walked through a copy is the argument of the call after the loop (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two 16-instruction N64 functions that differ only in the global: load a list head, copy one member to another in every
node, then call a function with no visible set-up. The target has `lw $a0, %lo(G)($a0); beqz $a0; addu $v1, $a0, $zero` and
walks `$v1`; ours loaded into `$v0` or `$v1`. m2c wrote the call as `f();` with a `(void)` prototype.

The source change, and the measured result before and after (the app's judge): `head = G; p = head; while (p != NULL) { .. }
f(head);`, 140 -> 0 for both. `$a0` is never written again before the `jal`, so it still holds the head: the argument needs
no instruction, and its copy into `$a0` is what gives the head that register. The callee's matched C takes the object
pointer. decomp-repair `void_callee_walked_list_head_argument` (#6264) makes it from the saved best and from m2c's draft.

Failed experiments that would otherwise be repeated: every spelling of the load and the guard without the argument: `p = G;
if (p) ..` 310, `if (G != NULL) { p = G; .. }` 215, the same in a `do { } while (0)` 140, a second local for the head 310. m2c's later
draft knew the argument but read the global again for the call and handed on an invented `arg1`: 710, and 100 with the
head in a local until `arg1` was dropped.

What is controlled evidence and what is one function: two functions, the same change; the 100 -> 0 step was judged on one.
