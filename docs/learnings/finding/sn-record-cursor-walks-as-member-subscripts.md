---
title: sn record cursor walks as member subscripts
kind: finding
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 131-instruction function of an N64 game: a pair loop over a global array of `0xC8`-byte records testing one `s32`
member, then two scans calling a handler per state (`lw $v0, 0x48($s0)`, `addiu $s0, $s0, 0xC8`, `beql`/`bnel`).
m2c's draft walks the array with several pointers. Flags: `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`, set for this function only (the address range's KMC default scored 1690 on its draft).

The source change, judged by the app's judge: every cursor written as the record's member subscripted by the loop's
counter, in `for` loops. Plain typed C is exact at once. From the draft (680): inner do/while cursors and both scan
loops and the outer cursor are all needed; C+D+H 60, all four 0.

The access spelling decides it: `((Rec *)base)[i].m` or an anonymous-record cast of the same layout is exact, while
the byte sum `base + i * 0xC8 + 0x48` scored 1950.

Failed: the walk families (`pointer_walk_to_index`, `symbol_walk_records`, `counter_companion`, `element_member_walk`,
`indexed_symbol_records` and others) gave no child. The do/while cursors are now the decomp-repair rule
`stepped_record_cursor_as_member_subscript` (#5354, 60 -> 0); the multi-arm and goto-loop cursors are on the repair
list.

The access spelling and the step scores are controlled; the profile is one function.
