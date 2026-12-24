---
title: A member's handle slot address and the next global handle share one pointer local, and the dead bit 16 test keeps the loads in place
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 324-instruction GBA actor update (`old_agbcc -mthumb-interwork -O2`): it resolves a member's heap handle and a
global handle against one base word, then branches on the actor's flags and sets two sprites' animations. The target
takes the member's address into `r2` (`adds r2, #0x84`), loads it, then loads the global's handle into `r2`, and both
resolves load the offset into the handle's own register.

The source change, and the measured result before and after (scores, the judge used):

Measured with the app's judge. A typed rewrite of the m2c draft (best 7960), with `static inline` animation setters,
scored 115. Then:

- `target = (T *)&self->child; base = gBase; child = *(T **)target;`, where `target` is the pointer later given the
  global's handle: 20, only the two loaded-offset registers left.
- The dead test between the load and the add, on both resolves (`p = (T *)(u32)*(u16 *)p; if ((u32)p & 0x10000) p = 0;
  p = (T *)((u32)p + base);`): exact. RetroReversing/decomp-repair#5302 lets `thumb_handle_resolve_bit16_guard` see
  this shape when the assignment is on the line under its `if`.

Failed experiments that would otherwise be repeated:

Value and slot forms of an inline resolve helper (50 to 940), `do { } while (0);` between the load and the add (10 to
20), volatile reads of the offset (20), and `prove_chain.py --families all` from the sources at 50 and 20.

What is controlled evidence and what is one function:

One function. That the dead test works by stopping `combine` from folding the load into the add is read from the RTL
dumps of the failing source.
