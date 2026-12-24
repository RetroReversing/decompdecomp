---
title: A goto ladder whose three arms share one call is a switch with a call in every case
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

A 93-instruction N64 menu input handler, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. m2c drafted
its last dispatch as `t = p->m; if (t == 1) { j = a; goto L; } if (t < 2) { if (t != 0) return 0; if (!cond) return
0; j = a; goto L; } if (t != 2) return 0; j = a; L: f(j);`.

The source is `switch (p->m) { case 0: if (cond) { f(a); } break; case 1: f(a); break; case 2: f(a); break; }`: jump.c
cross-jumps the three calls into one. That edit alone: 1000 -> 0 on the app's judge.

`case 0` falling through into `case 1: case 2:` (one shared label) scores 1445 from a typed rewrite: adjacent labels
on one arm become a range test, another compare tree.

Library family: `ladder_guarded_first_case_shared_call_switch`. `prove_chain.py --families all` on the draft had no
improving child among 249 before it. One function.
