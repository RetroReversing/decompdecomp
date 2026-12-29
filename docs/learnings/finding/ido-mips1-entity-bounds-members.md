---
title: IDO entity bounds arithmetic matches with named record members
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 entity initializer assigns two callbacks and calculates
a three-axis bounding-box midpoint when a flag bit is clear. The
draft reads the flag and six float bounds through raw offset casts.

The saved draft scored 680 under the project profile and 60 in
the isolated judge under MIPS I. The existing
`inferred_record_layout` family replaced those raw reads with
named members of one bounds-and-flags structure. It preserved
the actual offsets and kept the existing arithmetic. This scored
0 under the same MIPS I profile.

The app independently matched the same layout under a descriptive
type name and saved the exact source and profile. This comparison
covers one function. Individual member replacements were not
measured, and no extra control-flow or lifetime scaffolding was
needed.
