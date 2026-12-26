---
title: A ray tested against a rotated box, returned as a record, and the caller that stops an actor there: a macro's own distance local, box limits read before the offset (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbours of one N64 collision file (618 and 775 instructions), whose saved bests were m2c drafts at 31304 and 65973.
Both are byte-identical in the app, with no change of compiler or flags. The second is the callee of the first and returns
a `V3` by value (hidden pointer in `$a0`, three words copied out at the end).

**618 instructions, an actor stopped at a rotated obstacle**: 1785 at the first typed compile, 0 at the second.

- The two limits `half + margin` are written together, x first, above the stores of the rotated point: the loads then stay
  above the stores. Other orders 80, 1510 and 1560.
- The record that takes a value after the call is declared in the inner block (its slot is above the call's result
  temporary), a side word starts at 0 and its first bit is `|=`, and `ABS(x) < 0.01f` with the ternary macro is compared
  in place. From the record form (1971) one edit at a time: flag 1771, block scope 1965, order of the limits 1251.

**775 instructions, the ray against the box**: 845 at the first typed compile, 0 at the second.

- Nine `V3` locals 16 bytes apart, in slot order, of which most use only x and z.
- The clip against the box's top or bottom stands four times in the code and the face's tail twice: a macro each. The clip
  has a distance local of its own; sharing the face's `t` costs 60.
- The box's four limits are read before the offset from its owner is stored: `y0`, `y1`, then the two half sizes. After the
  owner's height 845, above the owner with the half sizes first 535 (both with the shared `t`; 475 with the second order's own `t`).
- `if (at.y > top && arg2)` with a `u8` parameter gives the target's two flags and `and`; no `&` is needed in the source.

From the first draft the library reaches 500 and, with decomp-repair #7351, 0. For the second, decomp-repair #7379 adds
the hidden result whose middle word is never set (11235 -> 10331) and the absolute difference pairs stored in a record
(2855 -> 2175). The library stops at 1870: writing the frame arrays' members in place of m2c's temporaries gave
nothing by itself (from 2175: the same or 2385 one at a time, 4362 with all, the two half sizes included), so the records and the macros were written by hand.

One case each; the figures are controlled (one aspect changed beside the exact source) unless they name a chain.
