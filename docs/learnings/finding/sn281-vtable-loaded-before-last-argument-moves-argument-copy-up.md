---
title: A virtual call through an inline helper loads its table too late; the empty cycle it leaves pulls an argument move down
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 C++ menu drawer (98 instructions, flags above). In the target `move $a1, $s0; move $s4, $a1` stand right after
the first call; in ours they stood just before the virtual call (`lh $a0, 0x30($t2)`, `jalr $v1`), and `$s0` and `$s1`
were exchanged. The call was written through an inline helper that takes the object and the arguments.

The `.sched` dump (`ready list at T-n`) shows the cause. sched1 works backwards, and the argument move, of low priority,
is placed at the first cycle where nothing else is ready. In ours the table load waited for the store of the last
coordinate and left such a cycle early. An inline helper evaluates all its arguments before its body, so the table can
never be loaded before that coordinate is computed and stored.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge` scores, then recorded exact by the app:

- the call written out, with the table and the adjusted object pointer first: `v = m->vt; th = (u8 *)m + v[6].d;
  y = r->y + r->h; p.y = y; rr = v[6].f(th, l, r, x, y);`: 820 -> 0.
- the same without `th` (the offset read in the call): 330. With `p.x` and `p.y` as the arguments instead of the locals
  just stored there: 285 to 340.

Failed experiments that would otherwise be repeated:

Statement orders, one-shot scopes and arms written twice around the helper call (about 3,000 forms, two matchers); a
second set of the copied pointer; the table loaded first but the offset read after the coordinate.

What is controlled evidence and what is one function:

One function, exact. The scheduling reason was read in its dump.
