---
title: SN GCC 2.8.1 head-break counted loops, element pointers and a double shared across tests
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an 887-instruction N64 drawing routine
(long runs of flag tests, counted loops over 0xCC-byte records, two 10-item loops around a stack array of flags),
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`, per function. The saved C under the address range's
KMC profile was far off; a typed rewrite judged 4086 at once under this one.

The source change, and the measured result before and after (scores, the judge used): exact app judge, everything
else in place for each line.

- `hidden[i] = f(x)` inside an inline helper with an out pointer, or plain `if (c) { hidden[i] = 1; } else
  { hidden[i] = f(x); }`: the target stores and loads the flag again (`sw; lw`). A `?:` or a returning helper keeps
  the value in a register (915 and 2993).
- `Sprite *ball = &A[j]; Sprite *shadow = &B[j];` at the head of the loop body sets the order of the strength-reduced
  address setups and increments (2145 without them; declaring them unused changes nothing).
- The loop counters of those two loops are their own locals (470 with one shared `i`), and their test is a `break`
  at the head of `for (j = 0; ; j++)`, which GCC does not rotate (1220 as `for (j = 0; j < 10; j++)` or
  `while (j < 10)`).
- A two-way call written `if (all) f(o, t[j]); else f(o, 0);` (790 as `f(o, all ? t[j] : 0)`).
- `v = a->z - K; if (v < 0.0 && ...) { v = a->x; if (v >= 0.0 && v < K2) ... }`: one `f64` local across the blocks
  gives the difference the register the value was loaded into (320 with the expressions written in the condition).

Failed experiments that would otherwise be repeated: a `do {} while (0)` after the flag store (915); spellings of the
float subtraction inside one block, including inline helpers and block locals (310-320); `-mfp64` (770).

What is controlled evidence and what is one function: all one function; the figures are single reversions from the
exact source.
