---
title: KMC GCC 2.7.2 -O2: a result cleared in the outer else arm, seen in the first branch's delay slot
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 84-instruction N64 scene loop, `gcc-2.7.2-kmc` with the project's own flags (no profile change). The target has
`beq $v0, $s3, L; move $s0, $zero`, and nothing at `L` clears `$s0`. m2c reads the slot as a statement before the branch or
inside the condition: `if ((t != -1) && (r = 0, A = 0, .., r = load(t), (r != 0)))`, where the clear is dead (the call
overwrites `r`) and GCC drops it (165). Written before the test, `r = 0; if (t != -1)`, reorg uses it for the call's
slot instead (570).

The clear is the first statement of the branch's target: `if (t != -1) { ..; r = load(t); if (r != 0) { .. } else { done = 1; }
} else { r = 0; done = 1; }`. reorg takes it into the slot because `r` is not live on the fallthrough, which sets it again.
With plain globals: 0. The same source with the best's `volatile` left on the first global stored: 275; the clear
added to m2c's one shared `else`: 485. All in the app's judge.

The sign: a `beq`/`bne` whose slot sets a value the fallthrough overwrites without reading. That statement belongs to the
other arm. Library: decomp-repair #6538, rule `comma_zeroed_result_nested_else_clear`, 165 -> 0 in one child.
