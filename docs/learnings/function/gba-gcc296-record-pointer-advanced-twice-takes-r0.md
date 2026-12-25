---
title: GCC 2.96, a record's base wanted in r0 but given r1: one pointer local set and advanced for two calls (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks, with -O2's passes
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 138-instruction Thumb menu page that fills a global's record, with two arms behind the epilogue. The profile is the one in
gba-gcc296-o2-passes-at-o1-keep-the-constant-arm. An earlier note said it needed GCC 3.0, because the plain C gives the target's
instructions there. It doesn't need it: GCC 2.96 gets there with the C below. The app recorded it and its copy at another address matched.

The hard part was `g->n = 0; f(g->text, e); g->x = 0xF; g->y = 1; g->a = g->b = h(g->text);`. The target loads the global into
`r0`, makes every store's address from it, forms `&g->a` and `&g->b`, and only then makes the argument in place (`adds r0, #0x96`).
Ours had the base in `r1`, then `adds r0, r1, #0; adds r0, #0x96`, and mixed the two stores' instructions.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

| step from the saved best | score |
| --- | --- |
| the saved best under the project's GCC 2.96 flags | 5275 |
| the same C under the profile above | 3250 |
| `slot = g->slot; e = &T[slot]` for `&T[g->slot]` | 2945 |
| `a = &g->a; b = &g->b; *a = *b = h(g->text);` alone, on the saved best | 1460 |
| both | 1155 |
| and one pointer for both calls: `p = (char *) g; ..; p += 0x96; f(p, e); p = (char *) g; ..; p += 0x96; *a = *b = h(p);` | 0 |

The rule: read in the `-da` dumps (`.lreg`), the base's register class. A sum with a constant that is a multiple of 4 up to 1020 is
one a stack pointer could take, and four of them (0x118 to 0x124) made the base's cheapest class `STACK_REG` (cost 14 against 24
for the low registers). Block-local allocation then doesn't get as far as the wish for `r0`, and the base takes `r1`. `local-alloc.c` only takes a
value that dies once. A pointer set and used up twice in the block goes to the global allocator, and there it gets `r0`. That
last step is inferred from the source's rule and the score; the matched C's own dump was not read.

decomp-repair #5707 has both rewrites as rules: `thumb_two_calls_record_pointer_advanced` (3250 -> 305) and
`thumb_record_table_index_before_base` (305 -> 0). They write the pointer as the record's type and need no byte offsets.

Failed experiments that would otherwise be repeated:

- With the first two edits in place, these stay at 1155: a record pointer local for the second run only, the argument in a local
  after the stores, the call's result in a local, the stores through `*(&g->x)`, `volatile` stores, inline helpers for either half.
- `do { } while (0)` round either store unmixes the two stores but leaves the base in `r1` (350, or 340 with `p += 0x96`). So does taking the
  argument's address before the stores (340).
- A typed `Work *w` set twice but not advanced (`h(w->text)`): 2550. The pointer has to become the argument.
- The loop counted up or down is the same code here (0 both ways).
- `prove_chain.py --families all` from 3250, without the new rules, stopped at 1870 at its cap of 400 variants.

What is controlled evidence and what is one function:

Each row is one edit on the same source, on one function; its copy is the same code. Identical instructions under GCC 3.0 are evidence about
the game's compiler, not that GCC 2.96 can't write the function.
