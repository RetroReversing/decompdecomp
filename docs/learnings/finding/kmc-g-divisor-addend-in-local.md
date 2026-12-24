---
title: A divisor's literal addend summed into its local gives the hazard nop (KMC GCC 2.7.2 -g)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 258-instruction N64 proximity-sound function, one row from exact: the target had two `nop`s between the load of
1.0f and the next `mul.s`, ours one.

`pitch = (base * base) / (den + 1.0f);` to `den += 1.0f; pitch = (base * base) / den;` (`den` not read again): 100 -> 0
with the app's judge. `den = t * base * base + 1.0f;` as the local's first value is exact too.

Also 0 to 10 but not exact: `pitch = base * base; pitch /= den + 1.0f;` and the sum written `1.0f + den` (100).

One function. The decomp-repair rule is `float_divisor_addend_compound` (#5337).
