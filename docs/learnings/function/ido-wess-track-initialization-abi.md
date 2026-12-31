---
title: IDO WESS track initialization needs native ABI and source order
kind: function
compiler: ido-5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A 179-instruction WESS track initializer matched the public `filltrackstat`
counterpart, but its saved void-pointer draft scored 6925. Reconstructing the
native records, call signatures, flag fields and initialization order produced
an exact match with the application's byte judge. The app saved the result as
matched, score 0; an independent local verification agreed on all 179 rows.

The complete profile was `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`.

## Native evidence before source spelling

The public WESS records supplied an 80-byte track, a track-data record whose
first member points to its header, and a 20-byte trigger attribute. A separately
verified caller agreed with the trigger attribute layout. The native loads
refined those declarations:

- Track-header halfwords at offsets 2, 4, 10, 12 and 14 used `lh`, including the
  patch, pitch, PPQ, tempo and label count. They needed signed declarations in
  this reconstruction, despite the public header's unsigned declarations.
- Trigger-attribute tempo at offset 12 used `lhu` and remained unsigned. The
  distinction matters even when both values are subsequently stored with `sh`.
- The rate calculation takes three short arguments. Its first argument is the
  result of a no-argument interval-rate call. The draft's retained track-pointer
  arguments were stale register values, not evidence of additional parameters.
  Public WESS declarations independently supported these call signatures.
- Native initialization wrote the first-byte flags individually: active set,
  timed cleared, looped cleared, skip cleared, off set. Named bitfields reproduced
  these separate byte stores; the public counterpart's combined flags expression
  did not describe the native statement sequence.

## Measured controls

Each row below was judged sequentially against the same target. These are
measurements from one reconstruction, not a generic compiler rule.

| Candidate or change | Profile | Score |
|---|---|---:|
| Public body with individual native flag fields | IDO 5.3 | 2055 |
| Signed header, temporarily signed attribute tempo | IDO 7.1 | 1620 |
| Correct signed header and unsigned attribute tempo | IDO 5.3 | 985 |
| Same candidate with `-g3` | IDO 5.3 | 1725 |
| Read sound class before patch type and active-voice assignments | IDO 5.3 | 705 |
| Read PPQ before assigning the stack cursor | IDO 5.3 | 180 |
| Read PPQ before the three position resets, then assign the cursor | IDO 5.3 | 0 |

The last three controls changed only initialization statement order. The final
180 points were three zero stores scheduled before the header read; moving that
read before the resets removed all remaining differences. The IDO 7.1 row also
had an incorrect attribute-tempo signedness, so it does not isolate a compiler
version effect. Adding `-g3` to the corrected IDO 5.3 candidate made it worse.

The combined ABI and record reconstruction is verified for this function; its
individual contributions were not all isolated. The ordering controls are
observations of this source under this profile, not a claim about an identified
IDO pass. Recovering records and bitfields requires native member-width,
flag-write and callee evidence. It is context dependent and cannot safely become
a generic text rewrite of a void-pointer draft. No padding, extra arguments,
forced addresses or register declarations were needed.
