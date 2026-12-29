---
title: a byte count tested against its wrap by guards, the mask on `$v0` not `$s0`: `if (--n == k)` on a u8 (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-29
---

An 80-instruction N64 table search, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`. The count is an `lbu` that is stepped
and tested against 0xFF by a guard before a loop and by another inside it. The target steps it with
`addiu $v0, $s0, -1; move $s0, $v0; andi $v0, $v0, 0xff`; ours had `andi $v0, $s0, 0xff` at both places, two register
rows and nothing else.

The saved best kept the count in an `s32` with a word temporary: `t = n - 1; n = t; if ((t & 0xFF) == k) return R;`,
then `i = 0; for (;;) { ..; n = t = n - 1; if ((t & 0xFF) == k2) return R; i++; }`. Measured by the app's judge:

- the index's `i = 0` moved above the first guard, alone: 10 (unchanged);
- the count a `u8`, both tests `if (--n == k)`, `i = 0` left below: 40. The masks are right, but the count and the index
  swap `$s0` and `$s1`;
- both together: 0.

A clean spelling is exact as well: `i = 0; while (--n != 0xFF) { ..; i++; } return R;`, as long as the inner call's error
is tested first (`if (rv != 0) return rv; return g();`). With `if (rv == 0) return g(); return rv;` that loop is 1040,
because the arms change places.

Failed: the pre-decrements against a literal 0xFF in the `for (;;)` form (511). The two locals that hold 0xFF there keep
the loop's constant in `$s4`. Earlier attempts retyped the count to `u8` without moving the zero (335 to 405).

One function. The mask half is the same as for the `do { } while (--n != 0xFF)` form (decomp-repair
`m2c_u16_temp_predec_do_while`); the guard form is decomp-repair `byte_wrap_countdown_guard_predec`, whose one child takes
the saved best to 0.
