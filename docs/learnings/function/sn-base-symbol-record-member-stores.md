---
title: SN byte stores off a lower base symbol's register are record members, not adjacent symbols
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 30-instruction N64 function, judged with `sn-n64-281 -O2 -G0 -mips3 -mgp32 -mfp32`. The target forms a symbol's
address (`lui` + `addiu %lo(BASE)`) and stores three bytes at `0xC`, `0xD` and `0xE` off that register. The machine
draft, made for KMC GCC 2.7.2, declared three adjacent address-named bytes instead, kept them in a `do {} while (0)`
after a call, and carried an unused `f32` parameter between the two integer ones.

The source change: declare `BASE` as a record with the three bytes as members, drop the unused parameter (the second
integer argument is read from `$a1`), and write the member stores before the call, without the fence.

Measured with the app's judge, from the draft at 1540 (under the SN profile): dropping the parameter alone 1300, record
members alone 420, both 180, both plus stores above the call 0. Record and drop with the call kept first and no fence
390. The plain typed rewrite scored 1690 under the draft's KMC profile, so try SN when stores go through `$v0`/`$v1`
pairs rather than `$at`.

Failed: `prove_chain --families all` from the draft stops at 1420 (`volatile_global_plain`, `store_run_order`).

This is one function.
