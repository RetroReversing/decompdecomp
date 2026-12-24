---
title: a read both if arms pass to one call may be a local set before the if (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: controlled
date: 2026-12-24
---

A 143-instruction N64 camera update, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target loads a call's first
argument (`lw $a0, 0xA4($a1)`) before the branch of the `if`/`else` whose two arms each make the call.

With the call written in both arms and the read spelled in each, the app's judge gave 800. Reading it once into a
local before the `if` gave 60, and then decomp-repair `byte_pointer_record_view` (or moving the local above the
previous float store) gave 0.

Failed: one call with a `mode` local or a `?:` argument (620 to 1980). `prove_chain --families all --combine 8` from
the 800 source found nothing better (333 of 339 children scored).

Controlled on one function. The library rule is `arm_common_read_argument_local_before_if`.
