---
title: IDO preserves a published unused scalar group beside a live vector
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-31
---

A native N64 adaptation of a published AI routine matched under IDO 7.1 with a live three-float
vector and five unused float scalars. The reference's complete automatic declaration block is
visible in [Quake-Tools `ai.qc`, `ai_run`](https://github.com/id-Software/Quake-Tools/blob/c0d1b91c74eb654365ac7755bc837e497caaca73/qcc/v101qc/ai.qc#L695).
That reference establishes the declarations' provenance; it is not the original N64 C source.

The historical typed near-match scored 9 and omitted those five scalars. The successful reconstruction
also corrected a used goal field from a word-sized integer to a pointer. Those two changes were
initially combined, so the historical 9 → 0 comparison alone did not isolate the declaration group.

A subsequent controlled ablation began from the independently verified exact source and deleted
**only the entire five-scalar group**. It kept the goal pointer type, the vector declaration, all other
declarations and every used statement unchanged. The used C statement text was byte-identical.
One attach-only private compile measured this child against the same target; it did not reopen,
edit or submit the matched function.

Both sources used exactly:

```text
ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

| Source with the used goal field fixed as a pointer | Score | Frame | Vector homes | Incoming float home |
| --- | ---: | ---: | --- | ---: |
| Exact source, complete published scalar group retained | 0 | `0x48` | `0x3C`, `0x40`, `0x44` | `0x48` |
| Same source, all five unused scalars deleted together | 9 | `0x38` | `0x2C`, `0x30`, `0x34` | `0x38` |

The full child diff contained exactly nine stack-operand differences. Opcodes, registers, branch
destinations and instruction order otherwise remained exact. Thus the complete group's presence
accounts for a `0x10` frame and home displacement in this fixed body and profile. The used pointer
correction alone is insufficient to reproduce that exact layout in this control.

This is a group result, not an allocation formula: five four-byte declarations must not be equated
to sixteen frame bytes by simple addition. Individual scalar contributions, internal packing and the
compiler pass responsible were not measured. No scalar subsets, declaration-order variants, width
changes or padding objects were tried. No claim is made that these were the original N64 locals.

Private evidence identifies the exact pair by full source SHA-256:

- Exact baseline: `b962999d3f0ec8a5b6ee651efaaeda3c6ba780afead183b6dca64f9ed6e69c70`.
- Whole-group deletion: `c3990190e75a27854ba4f9c4a9e9a05448ae4736675e077eb65eaad130316a46`.

These are controlled private game-compiler measurements, not synthetic regression tests. Source,
assembly and game data remain private. The exact baseline was already independently verified;
the ablation added one child compile, without repeating the baseline.

Read this beside the [published-unused-pointer omission control](../finding/ido-vector-declaration-order-unused-local.md)
recorded in PR #10829: that unused declaration could be omitted while preserving exact bytes, whereas
this complete group could not. The earlier [live-array frame observation](ido-o2-dead-read-keeps-unused-locals-frame.md)
and [array declaration-depth measurements](../finding/ido-frame-array-below-earlier-declarations.md)
already cover the broader IDO frame theme. This one-function result adds a source-evidenced whole-group
control, not a general rule to insert unused locals to fit a frame.
