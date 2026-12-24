---
title: a guarded global swap reads its member again at each use, and a delay-slot step is written once
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-24
---

A 90-instruction N64 HUD text drawer (sn-n64-281, -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64) that,
when a member is not -1, saves a global into a second member, sets the global to the first and passes the first to a
sprite call. The target tests `$v0`, copies it to `$a1` in the delay slot and again to `$v1`.

The source change (score 430 -> 0 in the app's judge): read the member again at each use (`if (p->a != -1) { p->b = G;
G = p->a; f(x, p->a); }`) instead of keeping it in a local and staging the old global; give the call the argument it had
lost; and write `s += 0x10;` once after the `if` that had it both before and at its end (the target's `bnel` delay slot
is one step, not two). decomp-repair rule `guarded_flag_swap_reread_step_after_if`.

Failed alone: the added argument with the local kept (445); the local kept and the old-value local removed (245); the
step moved alone (245 with the argument, 230 without); member reads without the step (110 to 135 with it, 475 without
the argument).

Controlled evidence: the eight combinations of the three edits, judged one by one. One function.
