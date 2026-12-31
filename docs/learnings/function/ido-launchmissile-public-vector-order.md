---
title: IDO LaunchMissile public vector addition order
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A native N64 counterpart of the public `LaunchMissile` routine in
`Quake-Tools/qcc/v101qc/wizard.qc` matched with IDO 7.1 and these exact flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The saved machine draft scored 4755. A whole canonical reconstruction scored 60:
the public automatic declaration group was two three-float vectors and one float
travel time, the native state was a record containing `self` and time, and vector
helpers had their actual input/output pointer contracts. In particular, the angle
helper consumed one pointer argument; an older near-source passed an extra float
that its callee overwrote before reading. The length helper returned the square-root
result in `$f0` despite a saved `void` annotation. These were combined source changes;
this comparison does not isolate which one fixed any particular instruction.

That canonical source had the target's frame, register allocation and instruction
order. Its six remaining operand differences were the first three component sums:
the target loaded the minimum bound before the origin, while the candidate loaded
the origin before the minimum bound into the same respective floating registers.
The candidate had written minimum bound plus origin. Restoring the public spelling,
origin plus minimum bound, across all three initial assignments changed 60 to 0
under the app's linked byte judge. The app then reverified and saved the exact
source, header and function-specific profile; its summary recorded matched, score 0.

This is one measured three-expression group, with the remaining source held fixed.
The axes were not judged individually. It establishes a source-order effect for
this function, without identifying an IDO pass or establishing a general operand
evaluation rule. The original N64 source text is unknown; the public counterpart
provides provenance for the reconstruction, not proof of textual identity.

The same pre-correction source scored 60 with IDO 5.3 using the flags above without
`-woff 649,838,712`, with the same six operand differences. An older retained
rewrite-chain source scored 21 but had oversized frames (0x78 or 0x88 against the
target's 0x50). Its smaller numeric score was not a reason to preserve its excess
temporaries or incorrect helper signature. No padding, volatile accesses, assembly,
or fabricated unused locals were added.

The existing `arithmetic_operand_order` family in `near_match_repairs.variants`
already offered each of the three exchanges. Offline composition of those children
recovered the exact source bytes after removing only the family's added operand
parentheses. The raw composed source differed by those parentheses; it was not
compiled or judged. This is source-generation coverage, not a separate measured
permuter recovery, and needs no new rule or family.

Game-derived source, targets and detailed diagnostic receipts remain private.
