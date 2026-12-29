---
title: A product drafted above a loop into a one-word frame array is written at its use, in a typed free-slot spawner (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: 113 Thumb instructions, `agbcc -mthumb-interwork
-O2` (the same C is exact under `old_agbcc` and with `-fprologue-bugfix`). A `u8` counter runs from 4 to 15 over a table of
0xB4-byte records (`movs #0xB4; muls`), fills the first free one, adds to a score by the kind given and leaves. One
product, `kind * 100`, is computed above the loop and kept in the frame (`movs r0, #0x64; muls r1, r0; str r1, [sp]`).

The source change, and the measured result before and after (scores, the isolated judge and then the app): the saved best,
m2c's draft with byte sums off a literal address, scored 1420. Written once from the target with the records of its matched
caller, a `for`, and every global a typed extern, it was 0 at the first compile. In steps from the best: `typed_draft` gives
695, and the last rows are the product's place. The draft had `s32 sp0[1]; sp0[0] = kind * 0x64;` before the loop, which
comes out before the counter's and the globals' set-up. `G += kind * 0x64;` at its use lets loop.c hoist it after them: 0.

Failed experiments that would otherwise be repeated: the slot as a plain `s32 sp0;` still set above the loop (695); the
product moved to its use in the untyped draft (2780, so type the records first).

What is controlled evidence and what is one function: the product's place was varied alone on the typed C. One function.
decomp-repair #7903 has the rule, `thumb_preloop_product_at_its_use`.
