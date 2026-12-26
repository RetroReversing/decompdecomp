---
title: a void callee whose result is the next call's first argument (KMC GCC 2.7.2, 75 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 104-instruction N64 script command that finds an object by number and passes it to one of three calls. The rows left were registers: `$s0` and
`$s3` exchanged, and `move $a0, $v0` in the target where the draft passes the saved local, `move $a0, $s3`.

- The finder was declared `void`, since its own matched C drops the result of its last call. Declared `s32`, with its result nested in the next call,
  `t = g(f(p, n));` for `f(p, n); t = g(p);`, at both places: 0 (the app's judge).
- One of the two places alone: 5 and 70. Both, with the `do { } while (0)` the saved best had round the second statement: 265, so strip the fence first (95 without
  the edit).

`move $a0, $v0` in the delay slot of the second of two calls in a row says that the first one returns a value, whatever the callee's matched C says.
Library: rule `void_result_next_call_first_argument` (decomp-repair #6394), 95 -> 0 in one step from the plain form.
