---
title: IDO MIPS I list insertion writes the forward link directly from the global head
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: controlled
date: 2026-12-26
families: [list_head_base_local_relink]
---

A 32-instruction N64 doubly linked list insertion saved and restored interrupt state. The target kept the global head's address in an argument register, loaded the old head into `$t6`, and used it to write the new node's forward link. It subsequently read that link to update the old head's backward link.

The inherited compiler selected `-mips2`. The target has `nop` after `lh` and `lw` where the loaded values have immediate uses, consistent with `-mips1`. The tested flags were `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

| Source or profile | Linked score |
|---|---:|
| Saved source and the inherited MIPS II profile | 290 |
| Saved source and MIPS I | 30 |
| MIPS I with the forward link set directly from the global, after clearing the backward link | 580 |
| MIPS I with the forward link set directly from the global, before clearing the backward link | 0 |

The 30-score source used the same local for the initial global head and the later read of the forward link. Keeping that local only for the later read made the initial load use `$t6` and restored the following temporary sequence. Separate head locals scored 265. Using an explicit pointer to the global head with the inline load scored 765.

The app applied the exact C and the MIPS I profile for this function. The assembly-gated rule produced the same C from the score-30 candidate. [decomp-repair #7449](https://github.com/RetroReversing/decomp-repair/pull/7449)
