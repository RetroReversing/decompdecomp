---
title: global display-list cursor held in a local, copied for the packet and stepped before the stores
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 66-instruction N64 frame routine: a guarded `gDPSetScissor` followed by a counted call loop.
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32` (per function; the address range's `-mfp64` allocates odd
float registers the target never uses). Target: `lw $v1, CURSOR; ...; move $a2, $v1; addiu $v1, $v1, 8; ...; sw w0,
0($a2); ...; sw $v1, CURSOR; ...; sw w1, 4($a2)`.

The source change, and the measured result before and after (scores, the judge used):

```c
Gfx *p = gfxCursor;
Gfx *g = p++;
g->w0 = 0xED000000;
g->w1 = ...;
gfxCursor = p;
```

The saved source wrote the packet through `t = gfxCursor;` and stepped the global after the stores (`+= 8` on a word
pointer, which is 32 bytes), and held a halfword global in a `{ u16 value; }` wrapper an earlier repair added. 705 -> 0
(app's judge). With the step first in this shape, plain struct members or `M2C_FIELD` stores, and either store order,
all score 0. Repair: decomp-repair rule `global_packet_copy_then_step` (decomp-repair #5454).

Failed experiments that would otherwise be repeated:

The cursor shape with the wrapper still there: 1310 (worse than 705). Removing the wrapper alone: 705. Writing the
block with `gfxCursor++` directly (`g = (Gfx *) gfxCursor++;`): 1060, the global is stored back at once; storing the
global before the packet words (`g = cursor; cursor = g + 1;`) 960. `prove_chain` with every family (400 judged): 705.

What is controlled evidence and what is one function:

One function. The cursor step and the wrapper's effect were each scored alone and together with the judge.
