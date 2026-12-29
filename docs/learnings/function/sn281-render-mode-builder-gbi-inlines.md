---
title: sn281 render-mode builder: five flags in a struct and two inline helpers
kind: function
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 200-instruction display-list state setter, `sn-n64-281 -G0 -mips3 -O2 -mfp64`, five flags stored at `0x10..0x20($sp)` and copied to a global at the end.

The source change, and the measured result before and after (scores, the judge used): app judge, saved draft 4537, typed rewrite 6210, then 0 with: the five flags as one struct assigned to the global at the end; gbi macros for every packet; `static inline pipeSync()`; `static inline setRenderState(state, alt, a0, a1, b0, b1)` that sets the two `gDPSetRenderMode` words in locals by `if (alt)`, so the arms share the final write; and at the top `pipeSyncEmitted = 0; gDPPipeSync(gfxDlCursor++); pipeSyncEmitted = 1;` (the inline there loses the first store, since the cursor load must stand between the two stores).

Failed experiments that would otherwise be repeated: ternaries as the arguments of the render-state inline (the words are folded to constants and no `or` is emitted).

What is controlled evidence and what is one function: one function.
