---
title: IDO operand and store order controls after typed vector recovery
kind: finding
compiler: IDO 7.1 / IDO 5.3 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

Once a faithful typed reconstruction is available, measure operand order and independent store order
separately before combining them. One adapted Quake `T_Damage` routine provided a four-compilation control:
its initial typed candidate had only vector-sum operand differences and client-accounting order differences.

The prerequisite recovery was substantial: two apparent scalar stack locals were actually three-float
vectors, one written by a vector helper and then normalized in place. The candidate also recovered entity
and global records and the pain callback's two-argument ABI. It preserved the console's client-event update,
numeric class identifiers, null guard and armor-bit clearing, and did not import the PC version's absent
team-play branch. Those prerequisites were combined, not isolated by the experiment below.

The two subsequent edits restored the
[published T_Damage source's order](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/combat.qc#L120): lower-bound components before upper-bound
components in each of three sums, and both client counters before the inflictor-pointer assignment.
This synthetic illustration shows the shapes only; it is neither the private source nor a compiled test:

```c
sum[i] = box.low[i] + box.high[i];
account.spent += cost;
account.saved += credit;
account.source = source;
```

All four candidates were measured against the same 225-instruction target under IDO 7.1:
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

| Sum operand order | Client store order | Linked-byte score |
| --- | --- | ---: |
| Upper then lower | Pointer before counters | 240 |
| Lower then upper | Pointer before counters | 180 |
| Upper then lower | Counters before pointer | 60 |
| Lower then upper | Counters before pointer | **0** |

The sum-only edit corrected six load-operand positions; the client-only edit corrected the accounting block's
ordering differences. Both were needed for the complete match. No new local storage, padding or volatile
access was introduced. These are controlled source-output observations, not a claim about an internal IDO
scheduler or allocator pass.

The unchanged initial typed candidate also scored **240** under IDO 5.3 with
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The corrected variants were not tested under that profile. This compares complete profiles, including the
listed warning-option difference, without isolating individual profile components. The earlier saved score
of 10650 was historical, not a newly measured untyped baseline.

The app verified the exact combined candidate in trial `b1497bb2ccfeb252b799`, but its save was rejected as
stale. The cause was not established. A fresh experiment using the unchanged source and candidate revision
returned exact trial `71d67a87c426bfce028e`; saving that receipt succeeded. The persisted source equalled the
verified candidate, its per-function profile agreed, and rereading the saved diff confirmed matched score 0
for all 225 instructions.

Existing repair inventories already include operand families such as `commute_factor`,
`commuted_factor_sites` and `commute_float_sum_before_integer_store`, and store-order families such as
`independent_field_store_order` and `equal_type_field_chain_order`. Listing them does not prove that they
emit this complete combination. This case establishes no need for a new pure-C repair family: recovering
the typed records and vector-output contracts was a prerequisite to these small order controls.

For the broader workflow, see
[retesting canonical source after a compiler profile change](ido-retest-canonical-source-after-profile-change.md).
Private sources and actual comparison logs remain in local evidence; no target assembly or ROM bytes are
published here. This is one controlled function case, not a compiler-wide rule or a synthetic regression test.
