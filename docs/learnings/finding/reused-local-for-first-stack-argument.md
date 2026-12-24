---
title: reused local for first stack argument
kind: finding
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A leaf-like draw method: several calls to one rectangle function with eleven arguments, the later ones passing the
same small constant (8) in several places. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

Symptom: with the constants written as literals, the frame is 8 bytes larger than the target's and the constant sits
in a saved register for two calls, while the target loads it again in `$t0` / `$v0` in each call. The target also loads
the fifth argument (the first on the stack) first, into `$t0`, in every call.

Source change: one local holds the fifth argument of each call, reassigned before each (`width = a; f(..., width, ...);
width = 8; f(..., width, 0x87, 8, 8, 8, ...); width = 0x15E; f(..., width, 3, 8, 8, 8, ...);`). cse ties the first
call's literal 8s to the local, and the local's reassignment ends that, so the next call loads its own. Judge: 1209 to 0.
The permuter rule is `call_run_stack_argument_local` (decomp-repair).

Failed experiments that need not be repeated: an inline wrapper with its parameters in any order (1519 to 1544), `u8`/`s16`
colour variables or typed prototypes (no change), a variable for the repeated mode argument with `do { } while (0)`
around some calls (974 at best), `-fno-rerun-cse-after-loop` (921 at best; not needed), other compilers (all worse).

One function; the measurements are controlled (one edit apart), but the reuse on only two of the three calls gives
355 to 769, so all three were needed here.
