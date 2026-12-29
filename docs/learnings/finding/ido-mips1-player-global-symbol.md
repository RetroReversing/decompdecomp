---
title: A named global closes an IDO MIPS I player-state match
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 29-instruction Quake N64 player-state helper reads a global word
as an argument to a call in one branch. The saved C used a cast and
dereference of the global's numeric address, while the project's
symbol table already recorded the global at that address.

The saved C scored 550 under MIPS II and 10 under MIPS I. The
existing `absolute_address_symbol` family turned the numeric
dereference into a named external word read. On MIPS I this
scored 0 in the isolated judge. The app independently rejudged
the same C, saved the MIPS I profile, and confirmed 0.

This one-function comparison holds the profile fixed for the
source edit. No other source edits were required, and the two
spelling variants were judged at the same linked address.
