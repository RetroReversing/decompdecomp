---
title: gba reused handle local and in place offset
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 314-instruction GBA object state update (old_agbcc -mthumb-interwork -O2). It resolves a heap handle
(`ldrh r5, [r5]; adds r5, r5, r0` after reading the reloc base), then one arm picks two random ranges and a table
height and the other sets two sprite animations. Only the first arm uses the height.

The source change, and the measured result before and after (scores, the judge used):

- Fresh typed C with inline `randRange`/`randBetween`/`setAnim` helpers, app judge: 16655 (saved draft) down to 45,
  register rows only. `randBetween(n)` as its own inline (not `randModulo(randNext(), hi - lo)` written at each
  site) took 4150..9310 to 50. Separate `x`, `y` locals per arm took 65 to 45.
- Reusing the handle's own local for the first arm's height (`child = (Actor *) (h << 8)`, read as
  `(u32) child`; the separate `s32 h` dropped): 45 -> 20. The handle was in r4 and the parameter copy in r5,
  the target has them the other way round.
- The in-place handle load `child = (Actor *) (u32) *(u16 *) child; if ((u32) child & 0x10000) child = 0;
  child = (Actor *) ((u32) child + base);` (never true for a halfword): 20 -> 0, the accepted match.
  Now rule `thumb_inplace_handle_offset_dead_test` (decomp-repair #5304).

Failed experiments that would otherwise be repeated:

- The handle local typed `u32`: the base address is loaded before the slot address, 3845.
- An inline resolve returning the value: an extra `adds` copy, 420.
- The dead test with no local reuse: 3830 to 3855.
- `prove_chain --families all` from the 45 and 20 sources: no child (before the rule existed).

What is controlled evidence and what is one function:

One function. The reason the reuse moves the registers (the reused pseudo conflicts with the range temporaries
in r4) is a hypothesis; the greg dump showed only the allocation order.
