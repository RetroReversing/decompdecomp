---
title: sn constant member store before array run
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-24
---

A 72-instruction N64 sprite-group initialiser, built by `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64` (its per-function profile said `gcc-2.7.2-kmc`, where the best was 615; the same C's matched twins are SN).
It sets a state word, points the group's name pointer at its own name array, fills nine array slots with
addresses and passes slot 0 to two calls.

Source changes and the judge's scores under the SN profile:

- A typed struct rewrite with the address passed straight to the first call: 385.
- The first call given the slot it just stored (`group->namesBuf[0]`, not `&D`): 205. The argument registers are then
  set up in the target's order except `$a3`.
- `group->initialized = 2;` written before the run (`names = namesBuf; namesBuf[0] = &A; ...`) instead of between
  the last two slots: 0. SN's scheduler places the store late in both, so only the source order shows, in the
  order of the calls' argument setup.

Failed: same-line statement layouts and reordering the run's address stores (best 160); a local holding the first
slot's address (385); the fourth argument typed `short` or `int` (205, identical code).

Repair: decomp-repair rule `constant_member_store_run_head` (205 -> 0 from the second state). One function.
