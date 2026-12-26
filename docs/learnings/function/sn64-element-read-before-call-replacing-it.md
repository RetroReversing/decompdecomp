---
title: An element's address formed before the call whose result replaces it: a dead read of the element (SN GCC 2.8.1, 5996 -> 0)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

An N64 effect drawer of 528 instructions updates `T[row][i] = f(..) * 4.0f;` in a loop. The target forms the
element's address (`sll`, `addu`) before the `jal` and keeps it in a saved register; ours formed it after the call.

`f32 old = T[row][i];` above the assignment, with `old` never used, fixes it: 5996 -> 0 as the only change to the finished
source (the app's byte judge accepts the match). cse gives the dead read's address to the store and flow then deletes the
read, so only the address stays live across the call. The original probably had a use of the old value that was compiled
out; the local is scaffolding, not evidence of a name. Rule `element_read_before_call_that_replaces_it` in decomp-repair.

The other steps in the same function:

- The second step of the row loop in the `for` header (`row--, shade += shadeStep`) instead of near the end of the body:
  7519 -> 4281. In a sibling of 505 instructions, `i++, nv += 4`: 80 -> 0. Rule `for_body_last_step_into_header`.
- A component just set to 0.0f and used as `cur.y + h` and `cur.y - h` is written `h` and `-h`: 4281 -> 0. Without
  `-ffast-math` the compiler keeps `add.s` with zero. The unmodified form is 0 under `-ffast-math`, which first looked
  like a wrong profile; the base flags were right.

Verified on these two functions only; why the dead read was there is not known.
