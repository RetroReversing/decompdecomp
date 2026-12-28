---
title: agbcc register rows from a hand-reduced record loop and a halfword step kept in locals
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 123-instruction GBA function steps two 8-byte cells in each of three records, then in each object of a counted list:
add the signed step beside the halfword, and subtract the signed limit when it is passed. The saved best was 250 and
five small-model runs did not move it: thirty register rows, and one missing `ldr r0, [r1]` of the global at the second
loop's head. The C had the target's instructions written out by hand (`off`, `k += 8`, `j -= 1`, a `goto` loop, the sum
and the limit in four locals).

Typed records with plain loops were 0 at the first compile:

    for (i = 0; i < 3; i++)
        for (j = 0; j < 2; j++) {
            p = &G->r[i].a[j];
            if (p->d != 0) {
                p->v += p->d;
                if (p->lim > 0) { if (p->v > p->lim) p->v -= p->lim; }
                else { if (p->v < p->lim) p->v -= p->lim; }
                G->flags[i] |= 0x40;

Reduced to edits of the best:

- The second loop as a `for` brings the global's reload back: 250 -> 130 (`goto_draft_restructured`).
- The four locals and two gotos as in-place updates of the halfword: 130 -> 40, but 250 -> 300 without the `for`
  (`thumb_halfword_step_limit_subtract_in_place`).
- The first loop as subscripts, the list loop's `i++` in its header: 40 -> 30
  (`thumb_reduced_record_row_loops_subscripted`).
- One inner counter for both loops: 30 -> 0 (`loop_counter_chain`).

Failed, so not worth repeating: the nested `if`/`else` as one `(lim > 0 && v > lim) || (lim <= 0 && v < lim)` is 2205.
The flag word must be a record's array member: `((s32 *) (G + 0x10))[i] |= 0x40` is 2000 with all the rest exact. The
cell's address as a plain sum is exact in the order `G + 0x20 + i * 0x24 + 4 + j * 8`; four other orders of the sum gave 1355
to 3815 where that one gave 660. Rules: decomp-repair PR 7855. Seen on one function.
