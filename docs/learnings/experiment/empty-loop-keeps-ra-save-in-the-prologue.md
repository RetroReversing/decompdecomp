---
title: An empty loop first keeps sw $ra second in the prologue, but unties the first zero store (SN GCC 2.8.1)
kind: experiment
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

A 160-instruction N64 camera routine without a call in its first block differs from the target by one instruction (60):
the target has `sw $ra, 0x74($sp)` second, ours after four `lui`/`lw`/`addiu` of the body. The scheduling dump shows why:
the prologue belongs to the first block, all its instructions and the body's loads have the same priority, and the
backward list takes the `sw $ra` right after a `sw $zero`, for the store unit.

An empty `do { } while (0);` before the first statement ends that block: the prologue stays as written, `$ra` second.
What the body's stores do then follows sched1's order alone:

| body after the empty loop | score |
|---|---|
| zero, zero, `rot.z = global`, `flag = 1` | 220: `sw $zero` rises above the `lui`s |
| `z = global`, `flag = 1`, zero, zero, `rot.z = z` | 21: the flag's `sw` comes before the two `sw $zero`, not after |

All 30 orders of the five statements with the empty loop at each of six places: 21 is the lowest. No better than 60
without the loop: `extern const`, array or struct declarations of each global, locals for the flag's address or value,
a comma expression, inline setters. Worse: chained `0.0f` (660), literal addresses (721 up, `$at` forms), a one-shot
loop round the body (305 to 330).

Matched since, with no loop: the vector is an initialiser at its declaration
(finding/sn281-vector-initialiser-keeps-ra-save-first.md). The empty loop is a probe, not the original source; what it shows is that the target's prologue was not
scheduled with the body.
