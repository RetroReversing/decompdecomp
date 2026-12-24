---
title: a shared double and a row-array element in a camera loop (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

A 379-instruction N64 camera update loop: a `while (1)` with a guard and `break`, a byte table of 32-byte rows of
halfwords behind a pointer, and a Gram-Schmidt step on two vectors. Full flags: `-G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp32` (`mtc1 $zero, $f21` in the target says 32-bit float registers). Saved best under
KMC GCC 2.7.2: 10145. A plain typed rewrite under SN was 3200.

Edits, exact judge:

- the loop written `while (1) { if (done != 0 || idleTimedOut != 0) break; ... }`: 3200 -> 1870;
- `a < b` between two globals written `b > a`, so the loads come in the target's order: 1840 -> 1280;
- `*(u16 *) (base + col * 2 + row * 32)` written `((u16 (*)[16]) base)[row][col]`: 1280 -> 340;
- `row` and `col` declared at function scope: 340 -> 125;
- the dot product and the later side value held in one function-level `f64`: 125 -> 0. Declaring both at function
  scope under two names stays at 125.

The last step is the one to remember: when only float register rows remain and a later block holds a double in the
register the target gave an earlier value, try one variable for both.
