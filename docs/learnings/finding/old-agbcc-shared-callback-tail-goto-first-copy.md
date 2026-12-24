---
title: Six inlined "set callback" copies that merge into one keep the resolve's lone b only when written with gotos
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
fix: Several arms that `b` into the first arm's `adds r0, r4, #0; adds r0, #0x84; ldr r1, [r0]`, which itself jumps into the last arm's resolve: write `state = X; goto first;` in the others, `first: h = o->h; if (h) goto resolve; else goto none;`, and one open resolve in the last arm.
---

What the function (or case) looked like and the exact compiler and flags:

A 380-instruction GBA input handler, `old_agbcc -mthumb-interwork -O2`: a ladder of button tests, seven of whose arms
set a result, resolve a u16 handle, poke the object behind it and store a callback. In the target five arms jump to the
first arm's handle load, the first arm jumps into the last arm's resolve, and one arm (the second) keeps its own
resolve and joins only at the last block. Both surviving resolves have a `beq` onto the arm's lone `b`.

The source change, and the measured result before and after (scores, the judge used):

All scores are the standalone judge's, on a scratch copy of the project with the function's end corrected (the listed
end cut off the epilogue, so the app could not judge it exactly at the time).

- One `static inline` setter with the never-true noreturn call in its resolve
  (`agbcc-dead-noreturn-call-keeps-beq-on-b.md`), at all seven sites: 15345. Without the call: 5100.
- The call only in the second arm's copy: 10. The last row is the merged resolve's `beq`, which goes past the lone `b`
  and the null test after it.
- The other six sites written open: `state = X; goto first;` in the middle ones, `first: h = o->h; if (h) goto resolve;
  else goto none;` in the first, one resolve in the last with the call at the end of its arm, and
  `if ((u16)(u32)p & 0x10000) p = 0;` after the join: 0.

Failed experiments that would otherwise be repeated:

- The setters kept, with the call in the second and the last arm's copies: 8210. Seven forms of the call in any of the
  six merging sites: 8210 or more.
- 756 trials of one never-true test or `do { } while (0)` at nine places of the setter: 10 at best.
- The goto form with `o->h` read again at `resolve:` instead of through `h`: 6445 (an extra `adds r2, r0, #0`).
- The middle arms going to the last arm (`goto last;`) instead of the first: 40. Without the test after the join: 5500 or more.

What is controlled evidence and what is one function:

One function, exact in the standalone judge only. That the call has to be in the copy which survives the merging agrees
with the entry named above. The gotos show that the bytes are reachable from C, not how the game was written.
