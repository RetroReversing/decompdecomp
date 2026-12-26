---
title: An object model drawer's packets go through one cursor loaded from the caller, one block each, in both arms too (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 94-instruction N64 drawer (model matrix, then six display-list packets, one of them different in each arm of an `if`): m2c's
draft 3020, exact at the first compile once written like its matched neighbour. The target copies the cursor before every
step (`addu $a0, $s0, $zero; addiu $s0, $s0, 8`).

m2c names each stage of the cursor (`temp_s0 = *arg0; temp_s0_2 = temp_s0 + 8; ..`), writes one packet's words through two of
them, steps an arm's copy into `var_s0`, and stores the last one back. Written as `{ s32 *p = cur; cur += 8; p[0] = A; p[1] = B; }` on one
local that is the only change needed: the draft's casts, byte offsets and `& 0xFF` tests may all stay (3020 -> 0).

`prove_chain --families all` stopped at 2360. Rule: `m2c_loaded_cursor_packet_arms` (decomp-repair #6683), which makes that one child.
