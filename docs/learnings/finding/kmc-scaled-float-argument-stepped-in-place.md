---
title: a float local's scaled call argument stepped in place keeps one float register (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

A HUD gauge function (340 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`) passed `(u16) (s32) (v * K + B)` to a call,
`v` a float local not read afterwards. The target kept the product, the sum and the conversion in `v`'s register.

`f(x, (u16) (s32) (v * K + B))` became `v *= K; v += B; f(x, (u16) (s32) v)`: 25 -> 0 (the app's judge). Now the rule
`float_argument_scaled_in_place` (decomp-repair).

Failed: `(v = v * K + B)` inside the argument (15); reusing the guard's own local for the scale alone (25).

Also in the same function: table scalars passed to one callee had to be unsized arrays read `[0]`, two at once (each
alone scored over 2500); the library's `call_global_pointer_arg` reaches that. One function.
