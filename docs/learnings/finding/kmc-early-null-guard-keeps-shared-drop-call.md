---
title: a loop-tail `if (p == NULL) { call; continue; }` keeps a second copy of the same call unmerged (KMC GCC 2.7.2 -g)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A loop whose body drops a pair record for several reasons, by the same call `drop(c->a, c, end)`: the target had one
`lw $a0; j <jal>; move $a1` block for the tests on the first pointer, a second identical block for the tests on the
other, and a null first pointer branching straight to the shared `jal`.

One function (584 instructions, app judge): goto-shared drop labels with the null case as the trailing `else` scored
545, the two blocks cross-jumped into one. Writing the null case first, `if (p == NULL) { drop(..); continue; }`, then
the labelled blocks, scored 0. `branch_orientation` in decomp-repair makes the same change.

Two other spellings matter on the way there:
- flag tests joined by `||` or `&&` on one word fold into one `andi`; separate `if`s or `goto`s keep them apart;
- `count++; object = node->body;` reloads the field where `object = node->body; count++;` reuses the register of
  the earlier test (1120 -> 785).
