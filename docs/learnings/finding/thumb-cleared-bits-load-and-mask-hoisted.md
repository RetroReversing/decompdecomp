---
title: thumb cleared bits load and mask hoisted
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-27
---

A 374-instruction GBA state switch, agbcc `-mthumb-interwork -O2`. In one case the target loads a flags word and builds
its negative mask (`ldr r3; movs r5,#0x41; rsbs r5,r5`), updates two other globals, then does `ands r3,r5; str`.

Source change: `G &= ~0x40;` after the two updates became `v = G; m = ~0x40; <updates>; G = v & m;` with `u32` locals.
Measured by the app's judge: 1925 with the plain statement, 0 with the two locals. With the load in a local but
`G = v & ~0x40;` it scored 855 (another spelling of the rest of the function), so the mask local matters too.

Failed: `prove_chain --families all --near` from the 855 source made no child that reaches it.
The rewrite is now decomp-repair `rule:thumb_cleared_bits_load_and_mask_hoisted` (RetroReversing/decomp-repair#7755).

Evidence: one function; the rule's child was checked on it and it makes no child on an unrelated candidate.
