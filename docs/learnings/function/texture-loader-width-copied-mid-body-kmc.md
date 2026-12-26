---
title: KMC GCC texture rectangle drawer whose width parameter is copied to a local halfway down
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 575-instruction N64 drawer that builds display-list packets for several texture formats. The saved best (m2c, 14976)
was a dead end. Written from the target with one block per packet (`{ Gfx *_g = gDispListCursor++; ... }`), a cursor that
is not volatile and an unsigned row in the scissored texture rectangle (so half of the macro folds away), the first
compile judged 2695.

The step that mattered: `width = w;` just before the `if`/`else` in the middle of the function, and `width` read after it:
735. A missing pipe sync after the rectangle and one step written as a single expression then gave 0. The final source
without the copy judges 1825, with the copy at the top of the function 1290: the place of the copy is what splits the
parameter's life.

`entry_parameter_clobber`, `entry_parameter_copy` and `loop_params_entry_copy` stop at 1635 here, because they copy at the
entry. decomp-repair: `parameter_copied_before_mid_body_test` (1825 -> 0). One function, no controlled test.
