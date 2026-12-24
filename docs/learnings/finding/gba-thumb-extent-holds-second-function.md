---
title: GBA Thumb: a function extent that holds a second function
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

Several open Thumb functions scored high only because their extent ran into the next function: after the return and
literal pool the target had another `push {..., lr}` prologue, or a short leaf ending `bx lr`. The diff shows only
`missing (target only)` rows at the end, or a candidate that emits a prefix of the target. The listing may show the
second function as a `.byte` blob.

`split_function(function, at=<second function's address>)` with no C change made the saved best byte-identical for
functions that had scored 200, 700 and 1900, and for two whose saved best covered under half of the extent. The
split-off halves then matched as ordinary small functions.

Check the split point: where the second function's body runs past the old extent, the split leaves a stub that still
needs extending. Two bytes of alignment padding before the next function are counted as a missing instruction.
