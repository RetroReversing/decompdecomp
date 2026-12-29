---
title: Hand-stepped cursors as subscripts, and a pointer or NULL stored by if/else, in a Thumb key search (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: 114 Thumb instructions, `agbcc -mthumb-interwork
-O2` (its exact C was judged under this profile only). Two nested loops look for a key in each path's word list and write
a 20-byte record per hit, with pointers to the 16-byte segments before and after it, or NULL. The target steps three
values beside the counter: the word list, the segments, and the segments less 0x10 (`movs r1, #0x10; negs r1, r1; adds r1,
r1, r6`).

The source change, and the measured result before and after (scores, the isolated judge and then the app): the saved best
(1470, register rows only) wrote those three cursors and a copy of zero by hand in a `goto` loop. Two counted `for` loops
over records, `ids[j]`, `&segs[j - 1]` and `&segs[j]`, leave the cursors to loop.c. With both pointers stored through a
ternary that is 4998; with the last one as an `if`/`else`, each arm storing to the member, 0:

    if (j < path->count - 1) { out[n].next = &segs[j]; } else { out[n].next = NULL; }

The first pointer's store is exact as a ternary or as an `if`/`else`.

Failed experiments that would otherwise be repeated: a local for the first pointer, set in the arms and stored once (2966 to
5162); in the hand-stepped form, declaration orders, counter widths and pointer types (all 1470 or worse).

What is controlled evidence and what is one function: the two stores' spellings were tried in all sixteen combinations of
eight and two on the same C. One function. The library reaches 0 from the saved best by itself, `nested_goto_loop` (1195) then
`cursor_counter_index` (0), so run `prove_chain.py --families all` before any register work.
