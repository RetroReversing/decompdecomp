---
title: null test leaving guard keeps failure block in default
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 183-instruction N64 pickup initialiser: an allocation, its null test, a 16-case `switch` through a jump table whose
`default:` sets a flag and returns 2, then shared setup and `return 0`. The target's `beqz` on the allocation goes to
the `default:` block, which sits between the last case and the shared code. gcc-2.7.2-kmc -O2 -g.

The source change, and the measured result before and after (scores, the judge used):

Every case written in full with `break` (GCC cross-jumps the equal tails). `if (p != NULL) { switch...; tail;
return 0; } flags |= 1; return 2;` scored 560 (fast_judge); the guard `if (p == NULL) { flags |= 1; return 2; }`
written first scored 0, confirmed by the app. decomp-repair rule `null_test_body_guard_return` makes that step.

Failed experiments that would otherwise be repeated:

Jumping from the `default:` to a shared failure label after the block stays at 560.

What is controlled evidence and what is one function:

One function.
