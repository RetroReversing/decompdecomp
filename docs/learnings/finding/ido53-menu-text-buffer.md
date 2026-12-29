---
title: IDO multiplayer menu formatting uses the full stack text buffer
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-29
---

A Quake N64 options menu formats several values for display. The destination is one shared 40-byte stack character buffer, passed
to the formatter, string copy, and text renderer.

The draft declared a one-word output and scored 595 under the
project profile. Previous trials scored 25 under IDO 7.1 MIPS I and
10 under IDO 5.3 MIPS I. A new isolated run reproduced 10 under
the profile above. The existing `stack_object_extent` family
expanded the word to the 40-byte buffer and reached 0.

A separate candidate declared the formatter variadically and
removed a third argument to the two-argument string copy, based on
the callee's register reads. It kept the full buffer and also
scored 0. The app saved that typed candidate and profile.

The two exact source forms establish that the buffer repair is
sufficient for this function and that the prototype cleanup
preserves the linked bytes. No additional repair was needed.
