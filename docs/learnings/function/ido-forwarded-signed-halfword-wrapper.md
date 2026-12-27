---
title: An exact IDO wrapper can still have the wrong return type
kind: function
compiler: IDO 7.1 and 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
families: allocation_schedule_bridge
---

A 15-instruction N64 wrapper forwards a field address and two doubles to a helper that returns a signed halfword. The wrapper's epilogue leaves the helper's result in the integer return register. Each of three caller sites consumes that register. Both the former void wrapper and the corrected signed halfword return compile to identical bytes under IDO 7.1 with the flags above plus `-woff 649,838,712`.

The app's exact-only matched-source replacement saved the signed return form and retained the previous source in history. Its call-signature check had identified the mismatch in a 48-instruction caller that passes the result as the next helper's first argument and stores its low halfword in two fields.

The caller's saved historical score was 225. Its retained alternate freshly scored 152 under IDO 5.3 with the flags above. An existing declaration-order repair moved the pointer locals before the word locals and produced an exact diagnostic. The version with the corrected signed return, pointer input, and typed helper prototypes also scored 0. The app independently applied that version after saving the corrected wrapper.
