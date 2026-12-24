---
title: display-list packet pointers taken first and filled in a shared tail: one packet block per command
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 142-instruction N64 palette loader on a
display-list cursor passed as a parameter, returned and stored to a global: a `switch` on a mode, two arms loading a
texture palette (six two-word commands), two arms setting only the palette mode, then one common sync command. The
target copies the cursor with `move $t5, $a1` in the first branch's delay slot.

The source change, and the measured result before and after (scores, the judge used): the saved best took every
packet pointer first (`p = cur; cur += 8;` six times), filled them through `*(s32 *)` in a tail that one arm reached
by `goto`, and carried an unused `f32` parameter: 1185 on the app's judge. A plain rewrite with one
`{ Gfx *g = gfx++; g->w0 = A; g->w1 = B; }` per command (the SDK's `gDPLoadTLUT` shape) in each arm was 0 on the
first compile. Reduced from the saved best: dropping the parameter alone 1200; also copying the tail into both arms
2870; also putting each pointer's `int *` stores right after its take 6260; the same stores as struct members of the
packet 120; then the argument's load as a typed struct member (`inferred_record_layout`) 0.

Failed experiments that would otherwise be repeated: `prove_chain --families all` from the saved best (with and
without the parameter) found nothing: no family moves the stores back to the takes.

What is controlled evidence and what is one function: one function. That the packet stores must be struct members
(6260 against 120) was measured here; the cause (GCC's in-struct alias rule letting global stores pass them) is a
hypothesis.
