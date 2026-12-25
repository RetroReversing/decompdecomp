---
title: a term that cancels in a tile-width macro leaves unread words between spill slots
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-25
---

What the function looked like: display-list drawers that cut an image into texture strips (`sw` packets through a global cursor,
the full SDK texture rectangle with its clamps, a `div` for the rows per strip). Every instruction right, and only the frame
differs: `addiu $sp, $sp, -0x50` where ours has `-0x48`, with a hole between two spill slots (`sw $v0, 0x10($sp)` and
`sw $t7, 0x20($sp)`; ours puts the second at `0x18($sp)`).

The cause: the SDK's load macros compute a tile's width from its corners, `((lrs) - (uls) + 1)`. Called with `lrs = s + w - 1`
it is `((s + w - 1) - s + 1 + 7) >> 3`, and combine cancels `s`: the code is exactly `(w + 7) >> 3`. The zero-extended byte load
of `s` is gone, but its pseudo keeps its reference count (the lreg dump still says `Register 128 used 3 times ... ST_REGS`, and no
insn sets it), so reload gives it a frame word nobody reads. One word for each cancelled `s`: the hole counts them. Here the
target has three, ours had one (the divide's own width), and the two tile descriptors gave the other two.

The source change, and the measured result (the project judge): `((p->w + 7) >> 3)` written
`((((p->s + p->w - 1) - p->s + 1) + 7) >> 3)` in both packets, 24 -> 0. An unused `s32 pad[2]` does not do it: a declared array
sits below the spill slots, not between them (2, the two rows of the first slot). A second function had no frame row but
`lhu; sll 16; sra 17` where the target has `lh; sra 1`: `(p->w >> 1)` of an `s16` member narrows, and
`(((s + p->w - 1) - s + 1) >> 1)` keeps the word arithmetic, 900 -> 0.

The library family `halfword_staged_shift_spill_slot` closes the first function too (24 -> 0) with another spelling, so no rule
was added for this one.

What is controlled evidence and what is one function: the frame words are read from the compiler's own dumps and the frame
edit was scored on one function, the word arithmetic on another; the matched sibling drawers have the same dead pseudos and the same holes. A matched source that carries
`s32 unused[2]` in such a drawer probably has this cause.
