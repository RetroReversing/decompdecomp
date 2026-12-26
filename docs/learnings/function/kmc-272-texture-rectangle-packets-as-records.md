---
title: KMC GCC texture rectangle builder: packets are records, not word pointers
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 116-instruction N64 display-list builder on a cursor parameter, saved best 6965 with every packet stored through
shared `s32 *` locals. Written as one block per packet with a two-word record (`{ Cmd *p = g++; p->w0 = ..; p->w1 = ..; }`)
it judged 150 at the first compile, and 0 with the height `s16` instead of `u16` (`andi 0xFFC`, not `0xFFF`, although the
target loads it with `lhu`).

With everything else right, `p[0]`/`p[1]` on an `s32 *` judged 365 and `p->w0`/`p->w1` 0: the rows left were
the order of the parameters' loads around the first stores (aliasing by the look of it; no dump was read). The clamp `x & (~x >> 31)` is `x < 0 ? 0 : x` on an `s16`, after the cursor's
load. A packet whose word differs by a test is written once in each arm.

decomp-repair: `word_pointer_packets_as_record_blocks` (6965 -> 2600), `sign_mask_zero_clamps_in_place_after_cursor_load`
(1035), the older `or_constant_lead` (220), `packet_coordinate_word_parameter_s16` (0). One function, no controlled test.
