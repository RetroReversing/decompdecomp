---
title: a pointer the last store leaves in r0 is the next call's argument (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

A 22-instruction Thumb leaf caller fills an eight-byte packet header through a pointer, then calls a sender. The target
ends `movs r3, #0; str r3, [r0, #4]; bl f`: every constant is in `r3` and the pointer in `r0`. m2c wrote the call as
`f()`, because nothing sets `r0` just before the `bl`.

Register-only rows were two causes on top of each other:

| C | agbcc `-mthumb-interwork -O2` | camelot-gcc |
| --- | --- | --- |
| draft, `f();` | 75 | 265 |
| `f(p);` | 75 | 0 |

Under agbcc the argument changes nothing, so its score hides that the call is wrong; under GCC 2.96 a pointer that isn't
an argument takes `r3` like any other scratch value. So when a profile change makes a draft worse (75 -> 265), read its
rows before going back: a value the target keeps in `r0` up to a `bl` is an argument.
(`gba-r3-first-is-gcc-296-not-agbcc.md` is the finding about the compiler.)

decomp-repair rule `thumb_stored_base_still_in_r0_argument` (#5633) gives the edit from m2c's draft: 265 -> 0, one child.

Failed: old_agbcc, agbcc-fe8j and prodg-gba-2.95.2 at `-O2`, with and without the argument (75 each). camelot-gcc without
`-mthumb` builds ARM code (5850), which says nothing about the C. Without the rule, `prove_chain.py --families all` from the draft
stopped at 70 (`local_weight_ladder`, scaffolding).

The scores are the exact judge's on one function; the rule's guard was also checked against a target that stores through
another register (no child).
