---
title: IDO O2 used allocation and call-result intermediates can improve frame homes at an unchanged score
kind: finding
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 131-instruction initialization routine had fragmented call-passed objects and incorrectly inferred pointer
prototypes. Recovering usable native layouts from the target and callees produced three aggregates of 16, 28 and
60 bytes. This establishes usable layouts for the reconstruction, not the original typedef sizes or declaration
names. The typed source then had exactly the target's opcodes, registers and instruction order, but 34 stack-offset
differences.

Every row below used `ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712` with the
standalone exact linked judge. The final source was also reverified and saved by the app; reading the saved source,
function profile and candidate again confirmed the same source and score 0.

| Source | Score | Frame and object homes |
| --- | --- | --- |
| Typed aggregates and direct allocation/count expressions | 34 | Frame `0xA0` instead of `0xB8`; aggregate homes all `0x18` too low; scalar spill distances differed |
| Five used allocation intermediates retained | 34 | Frame `0xB0`; every touched stack offset now uniformly `0x8` too low |
| Both existing count-call results also retained separately | 0 | Frame, aggregate homes and scalar spills all exact |

The five intermediates were the three rounded allocation lengths, one allocation's returned buffer pointer and
the raw length used to size another allocation. Each local supplied a real later operation. The final step named
the two existing count results separately, where their calls already occurred. It did not cache one count across
the allocation or loader. These fictitious API fragments illustrate only that last source transformation:

```c
/* Before, at two separate points in the routine. */
bytes = resource_bytes(0, resource_count());
/* Allocation and other work remain here. */
load_resources(0, resource_count(), destination);

/* After: declarations with the other function locals. */
int sizing_count;
int loading_count;
/* Each assignment stays at the original call's evaluation point. */
sizing_count = resource_count();
bytes = resource_bytes(0, sizing_count);
/* The same allocation and other work remain here. */
loading_count = resource_count();
load_resources(0, loading_count, destination);
```

The middle source was useful even though its weighted score stayed at 34: the diff showed that several different
frame distances had become one consistent eight-byte displacement. Keep the actual stack-offset changes beside
the score when evaluating a reconstruction. An unchanged count of differing instructions can hide a useful
change in their operands.

An unchanged-source IDO 5.3 control with the same flags also scored 34 on the initial typed source. The five used
allocation stages alone did not reach zero. No unused locals, padding, larger guessed object extents, `volatile`
or extra calls were used. The allocation expressions, count evaluations and intervening effects stayed in their
original order throughout.

This is one verified match with controlled source comparisons. That IDO retains declaration-backed scalar homes
even when the values stay in registers is consistent with the output; the internal compiler explanation remains
a hypothesis here. The experiment does not prove that these were the original game's locals, or that staging
arbitrary expressions improves a frame.

Existing [declaration-order evidence](ido-spill-copy-slot-promote.md) explains why real scalar homes deserve
attention. This case adds the equal-score intermediate and the recovery of used allocation/count values;
[paired call-result guards](ido53-paired-call-result-guards.md) concern a different control-flow change. No new
general guide or automatic rewrite is established by this one result.
