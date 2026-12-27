---
title: agbcc reloads a switch's address or constant in some cases because each case label has its own use
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

A 696-instruction GBA `switch` on a global with 45 sparse labels. The target keeps the global's address in `r5` in most cases
and loads it again in a few of the deepest ones; there it also loads the constant `0x501` again, which the compare
tree already has in a register. A draft that shared everything (29 rows off) had been matched by writing the
reloading stores through a literal address (`*(s16 *)0x03002F58`) and the constant as an invented symbol.

**The rule.** `cse_end_of_basic_block` (cse.c) carries what it knows along a path of at most `PATHLENGTH` (10) followed
branches. A branch counts only when its label has one use and stands behind a barrier. Two labels stacked on one
body (`case 0x501: case 0x1001: f(); break;`) are two uses, so the compare with `0x501`, the root of the tree, did not
count, and the path reached one level deeper than the target's. The same body written once per label counts, cse gives
up one level earlier, and cross-jumping merges the copies again, so the final code shows no trace of them.

**The fix.** Write the shared body once per label, first for the label nearest the tree's root. Plain `D_03002F58` and
`0x501` then match everywhere, and the `goto`s between cases go too. Family: `split_case_labels`.

**How to see it.** List each case's depth in the compare tree and whether it reuses or reloads. If the reloads start at
one depth on one side of the tree, the path length decides it, not the C of those cases.

Also in this function: `{ s16 r = f() & 0xF; G = r * 32 + 0x30; }` keeps loop.c from lifting `G`'s address out of the loop;
`G = (f() & 0xF) * 32 + 0x30;` lets it (5 rows).
