---
title: A queue walker with per-entry callbacks was plain C under the default profile, not the recorded one
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 91-instruction loop over 0x30-byte entries: skip entries of another layer, call the entry's callback through a
pointer (`jalr`) with the display-list cursor stored to its global in the delay slot and loaded back after it, else
build the entry's packets. Its recorded per-function profile was KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.

Plain typed C was exact (score 0) at the first compile under `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`: `for (i = 0; i < count; i++) { Entry *e = &base[i]; ... }`, `gfx = f(e, gfx)` after a
pipe-sync packet written `gfx++`, `G = gfx; e->draw(e); gfx = G;`, and the tail's display-list packet.

Before: m2c's draft 1496 under this profile, 910 with the cursor stored before the indirect call (repair rule
`call_slot_store_before_call`), 690 after one more library step. Under the recorded profile the draft scored 1307 and
the reordered draft 1820, so a search kept to that profile ranked a version that stored after the call (wrong
program) above the faithful one.

One function: try the project's default profile with a plain rewrite before tuning under a recorded one.
