---
title: agbcc keeps a halfword parameter's sign extension before a sum when the added member is signed too
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: an 80-instruction GBA function (`agbcc
-mthumb-interwork -O2`) that passes `arg2 + rec.x` and `arg3 + rec.y` to a callee with halfword parameters. The target
extends the parameter and the sum but not the member:

    lsls r1, r6, #0x10 ; asrs r1, r1, #0x10 ; ldrh r2, [r2] ; adds r1, r1, r2 ; lsls r1, r1, #0x10 ; lsrs r1, r1, #0x10

**The rule.** `ldrh` does not mean the member is `u16`. With the parameter and the member both `s16`, and the callee's
parameter `u16`, combine has two extensions feeding one truncated sum and drops the member's (`ldrsh` becomes `ldrh`),
which leaves the parameter's `lsls; asrs`. With the member `u16` the parameter's is the only one, and that is dropped.

The source change, and the measured result (standalone judge; 0 in the app too): plain C with every parameter and member `s16`
and the callee `(Obj *, u16, u16)`: 0 at the first compile. From it: members `u16` 2550; parameters `u16` with `(s16)`
casts 2550; the callee `(Obj *, s16, s16)` 800 (`asrs` for the last `lsrs`), although the callee's own matched C says `s16`.
The saved best was 1835. decomp-repair rule `thumb_signed_halfword_sum_members_and_parameters` (#7737).

Failed experiments that would otherwise be repeated: casts on the sum, on the operands or both, staging the sums in `s16`,
`u16` or `s32` locals or in an inline helper's parameters: none kept the pair while any of the three types was wrong.
Compare [agbcc-abs-keeps-narrow-argument-extension](agbcc-abs-keeps-narrow-argument-extension.md), where the
operand is a table read and not a parameter: try the types first, `abs` second.

What is controlled evidence and what is one function: the three types were each undone alone. One function. Which
operand combine drops was read from the output, not from its source.
