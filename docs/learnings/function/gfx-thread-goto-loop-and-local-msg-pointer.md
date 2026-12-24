---
title: graphics task thread: goto message loop and a local pointer to the event message byte
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 284-instruction graphics-task thread: a `switch` on a message's type byte inside an endless receive loop, with a
u64 time difference converted to `f32`. The project's flags lacked `-g` (empty delay slots); the exact profile adds it.

Judged exact by the app. Scores from the typed rewrite, `fast_judge.py`, same profile:

- Nested `while (1) { clear; while (1) { receive; switch; } }` with a `goto` to leave the inner loop: 1630.
- One `while (1)` with the clear at its top, a `loop:` label before the receive and `goto loop;` in the cases: 1100.
- Plus `u8 *p = &D_eventMsg; *p = 0x81;` before the first `osCreateMesgQueue`, with `p` passed to `osSetEventMesg`
  (the target keeps the byte's address in `$s0` and stores through it): 0.
- The u64 difference is `(f32) (osGetTime() - *(u64 *) &timeHi)`; the compiler writes the `__cmpdi2` / `__floatdisf`
  sequence itself.

The library reaches it from the nested-loop form by itself: `prove_chain.py` picks `symbol_address_local` (530), then
`loop_goto_form` (0). No new repair is needed for these two steps. This is one function.
