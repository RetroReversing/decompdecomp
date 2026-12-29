---
title: GBA wrapper drafts differ only in their signature
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: small GBA wrappers whose m2c draft is
`void` while the target ends `pop {r1}; bx r1`, or whose draft has its arguments one register low (the target reads
r1 and never r0). agbcc -mthumb-interwork -O2.

The source change, and the measured result before and after (scores, the judge used): `return` the last call with an
`s32` return type (10 -> 0, five functions); add `s32 unused_parameter` first (10 and 15 -> 0, two functions); both
together (15 -> 0; each alone 10 and 5). The app's judge, on the saved machine drafts.

Failed experiments that would otherwise be repeated: the Python package's `unused_parameter_insert` only appends
parameters; the leading one is the pinned Rust library's (`library_registry.run_rule`). `registry.run` raises for a
rule only the pinned library has.

What is controlled evidence and what is one function: eight functions of one game, plus one through a function
pointer that needs decomp-repair #8298.
