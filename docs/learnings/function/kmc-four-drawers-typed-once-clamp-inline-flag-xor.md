---
title: Four N64 race functions (562 to 1003 instructions) typed once from the target: clamp inlines, corner and size locals, a mask-test xor, scalar globals read as members
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 562-instruction audio and object update, a 579-instruction HUD drawer, a 598-instruction camera update and a 1003-instruction
object drawer that writes display-list packets through a global cursor. Each was written once from the target with typed records;
the saved drafts (10080 to 47840) were not tuned. No profile change.

The source change, and the measured result before and after (scores, the app's judge):

- A clamp as a `static inline` helper that returns from both arms (`if (t < K) return t; return K;`): 360 -> 0 in the first
  function. In the HUD drawer the interpolated value goes straight into the inline helper, `x0 = floorZero(lerp(..))`, not through
  a float local: 1113 -> 243.
- A viewport's rectangle: corner and size locals (`x = vtrans[0] - vscale[0]; y = ..; h = vscale[1] * 2; w = vscale[0] * 2;`), not
  the four raw reads summed at the use: 243 -> 0, and the frame's last 16 bytes come with it, no pad. Declared x, y, w, h it is
  10. decomp-repair rule `viewport_centre_extent_locals_to_corner_size`.
- Normalising with one reused length (`len = 1.0f / len; v->x *= len; ..`) instead of a second local: 180 -> 0.
- The object drawer was 12455 at its first compile. Of its scalar globals, the level-of-detail setting read as a record's member
  (`extern struct { s32 v; } G;`) gave 10410 -> 3370 alone, and with three asset pointers read the same way 1915. The emitter pointer
  too: 1915 -> 1090. A plain scalar load rises above the packet stores; a member load stays behind them, so the rows say which
  globals need it: the frame index, the segment base and the palette pointer got worse or did not move.
- Cull mode, a flag inverted for one camera mode. The target has `xori R, bit, 1; beqz R` in one arm and `beqz bit` in the
  other. `C ? flag ^ 1 : flag` folds to `beq bit, 1` (400 with the rest matched) and `C ? !flag : flag` is 2060;
  `if (((o->flags & BIT) != 0) ^ (C))` is 0, and so is a one-bit field xor the test. Through a flag local the xor stays 400.
  decomp-repair rule `flag_ternary_toggle_to_mask_test_xor`.
- The last 60 points were the order of seven loads into locals, two of them spilled. In sched2 every load through a pointer
  conflicts with the spill's store, so a load that stands above the `sw` in the target is above that local's statement in the
  source: model, palette, texture, then the two spilled ones, then the rest (60 -> 0).

Failed experiments that would otherwise be repeated:

- The order search first missed the answer because its variants' file names differed only in case (`mptdgD.c`, `mptDgd.c`) and
  macOS's file system is case-insensitive: one overwrote the other. Name generated variants without relying on case.
- Reordering the locals' declarations (203) or reading the palette pointer as a member (60) did not move those loads.

What is controlled evidence and what is one function:

Each score change above was measured on one function with the rest of its source held still. The scheduler explanation of the load
order was read off the results, not from the compiler's notes.
