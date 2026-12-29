---
title: libultra env.c _pullSubFrame written from the published source
kind: function
compiler: gcc-2.8.1-pm-sn-as -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-29
---

What it looked like: libultra `env.c` `_pullSubFrame` (envelope mixer, 187 instructions): two `aSetBuffer`, two rate
calls with the `eqpower` table (`lui $at; addu; lh`), five `aSetVolume` and an `aEnvMixer` in each arm.

Saved 6602 (m2c draft). Written from the published body with the SDK's `abi.h` macros spelled out: 905 under
`sn-n64-281 ... -mfp64` (the table's address is hoisted into a saved register) and 0 under
`gcc-2.8.1-pm-sn-as -G0 -mips3 -O2 -mfp32`, with no change to the source. Judged by the app's judge.

Failed: every SN flag variant (905), SN 2.7.2 (1065, 9506), KMC 2.7.2 (3940).
