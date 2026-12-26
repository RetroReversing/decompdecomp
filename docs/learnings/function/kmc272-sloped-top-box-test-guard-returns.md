---
title: A box test against a sloped top: guard returns, and one s32 local for the bound and both heights
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two 95-instruction N64 leaves, twins one axis apart: two truncated bounds, a float test, then the height of a box's top, flat or
interpolated by a flag bit. Both stood at 3140 as m2c's nested ifs round a result local.

Exact (app's judge) as guards: both bounds set first (`b = p->z1 + r; a = p->z0 + r;`), each test with its own `return 0;`, and in
each sloped arm `b = (s32) (slope); b += s->y0; if (b <= p->y0) return 0;`, the flat arm testing the field directly.

The sign in the target is `$v1` three times: `mfc1 $v1` for the first bound, and `mfc1 $v1; addu $v1, $v1, $a2; mtc1 $v1` in each arm. One
local holds all three; then `$v0` is free for the flag masks and the first flag branch is a plain `beqz`, not `beql`. The `mtc1; cvt.s.w`
stays in each arm, before the shared `c.le.s`, only when the sum is a statement of its own.

Measured (isolated judge): heights in no local 1230, the sum in the test 1210, the flat arm's height in the local too 1010, one float
height for the three arms 1690 (1035 with the stepped local), an `s32` height tested once after the arms 1475.

Typed records or m2c's casts, with or without its `s16` temporaries: all 0. decomp-repair rule `sloped_top_box_test_guard_returns` goes from
m2c's draft to 0 in one child; the families shipped before it stopped at 1940.
