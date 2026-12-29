---
title: Thumb tile-map copy with wraparound - the size computed after its masks, a DMA block per transfer
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA function (128 instructions) that copies a rectangle into a wrapping tile map, one or two DMA transfers a row. The
saved best (3568) kept what the compiler had made: control words in locals set before a guarded `do { } while`, and one
last store shared by both arms.

The source change, scored by the app's judge (0) and `fast_judge.py`. Written once from the target with a layer record, a
`for` loop and a DMA macro per transfer it was 505 at the first compile, then 0. The same as edits of the saved best:

- `xmask = (1 << p->xbits) - 1; ymask = (1 << p->ybits) - 1; width = 1 << p->xbits;` instead of the width first and
  `width - 1`: 3568 -> 3173 (typed rewrite: 505 -> 0). The target has `lsls r1, r2; subs r2, r1, #1; mov r8, r2` and
  stores the width to its slot after the second mask's; the width first gives `str` at once and `subs r3, #1`.
- the `for` loop with a DMA block in each arm, no control-word locals and no shared store: 3173 -> 900.
- `even = ~1;` in a local set before the stride's load, then `w & even`, `x & even`, `sx &= even`: 900 -> 385. The target
  builds the mask (`movs r3, #2; negs r3, r3`) well before the first `ands`.
- the destination column masked twice in one local (`x &= xmask;`): 385 -> 0.

Failed: parts of the loop step alone are worse (the shared store copied into the arms 3238; the control words inlined as
well 4660; the width difference too 4949). `~1` as a literal in the typed source: 640. old_agbcc: 25.

decomp-repair #7928: rules `thumb_bit_count_after_its_masks`, `thumb_shared_clear_mask_set_early`,
`thumb_masked_copy_kept_in_one_local`. The loop step is on the repair list.

Controlled: the edits above were scored one at a time from the saved best and in the typed source.
