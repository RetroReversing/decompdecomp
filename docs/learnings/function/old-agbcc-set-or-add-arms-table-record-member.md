---
title: old_agbcc: a set-or-add command matches as members of the pointer global's record, not a cast byte pointer
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

An 81-instruction GBA script command (`if (flag & 1) X = v; else X += v;` on one of two tables, then `flags |= 0x40`),
in a project whose default is `agbcc -mthumb-interwork -O2`. The saved best was 100 there, all register rows:
the target keeps a halfword in `r6` (`ldrh r6, [r1, #0x22]; ldrh r4, [r4, #2]; adds r0, r6, r4`, later
`ldrb r6, [r4, #1]; ands r0, r6`) although lower registers look free. It is exact under
`old_agbcc -mthumb-interwork -O2`.

**The sign of the other compiler.** `r6` for a value used once, taken in turn with `r1` and `r4`, is a reload register.
About 1,500 spellings of the plain typed C were judged under agbcc and none matched (its best pushed only `r4` and `r5`);
one of them was exact under old_agbcc as it stood. So judge a plain typed rewrite under both compilers
before tuning it, even when it is far worse than the best under the default one (505 against 100 here).

**The source.** `extern G *D;` with `G` a union of the record (a word table at 0x10, a pointer at 0xC8) and the array of
0x24-byte elements at offset 0; `D->e[i].v = ev->val;` / `D->e[i].v += ev->val;`, `D->flags[i] |= 0x40;`, and the
second table through `r = &D->recs[i - 4]`. `if (ev->flag & 1)` and `t = 1; t &= ev->flag; if (t)` both give 0.

**The edits from the saved best**, isolated judge, old_agbcc:

| edit | score |
|---|---|
| saved best | 635 |
| second table: store in each arm (`X = v; } else { X += v; }`) and not `a = ..;` in both, `X = a;` after | 200 |
| first table and the flag word as members of the global's record | 340 |
| both | 0 |

decomp-repair rule `thumb_set_or_add_arms_table_record_members` (#7861) makes both in one child.

**Failed, not worth repeating** (old_agbcc, the rest exact): the element as a cast on a byte pointer
(`((El *)D)[i].v` or `(El *)(D + i * 0x24)`), 30: `adds r0, r0, r1` for `adds r1, r1, r0`; the global as
`*(G **)0x03005F78`, 505; the pointer's address in a local set once before the test, 1135; the flag word as
`((u32 *)(D + 0x10))[i]`, over 1400. `prove_chain --families all` from the saved best stopped at 150.

One function; the table is controlled (each edit undone alone from the exact C or added alone to the best). That `r6`
is a reload register is read from agbcc's `-dg` dump of the same C, not from old_agbcc's: a hypothesis there.
