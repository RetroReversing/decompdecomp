---
title: Inline typed record reads recover an IDO text buffer frame
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 146-instruction N64 HUD routine passes fields from a shared menu
table to render calls. The target scales the active view by eight and
loads a word and two signed halfwords. It also formats two fields in a
single eight-byte stack buffer. A previously matched table consumer
establishes the three-view record array and its field types.

The saved byte-offset pointer version scored **415** with the active
flags. The matched source reads the corresponding typed records directly
at each call. It also uses the verified variadic formatter and render
declarations and the original format-string symbols. The app verified
**415 → 0** with the active flags.

With `-g3` appended, the saved source used a 0x38 frame and put the
buffer at 0x30 instead of the target frame of 0x30 and buffer offset
of 0x28. Its score was **265**. The inline typed source scored **120**
with `-g3`. The frame and buffer then matched, and the only remaining
differences were the order of the initial stack adjustment and return
address save relative to the first table address calculation.

Moving the local declarations or qualifying the locals with `register`
got at best **261** with the saved byte-address shape under `-g3`.
Adding a raw row local at just the first call to the otherwise inline
source again scored **265**. A typed row pointer at the first call
scored **1355**. These are one-function controls. The table layout came
from separately matched source and agreed with the target's word and
halfword access offsets.
