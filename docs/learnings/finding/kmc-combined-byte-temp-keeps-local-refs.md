---
title: kmc combined byte temp keeps local refs
kind: finding
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-29
---

What the case looked like: a 106-instruction N64 settings loader, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`,
score 40: two locals loaded in one block (a word, then a byte stored as a halfword) had `$a0`/`$a1` swapped.

The source change (40 -> 0, app judge): an earlier byte-to-global store, `G = A[i];`, written through the word local,
`w = A[i]; G = w & 0xFF;`. The `.flow` dump then shows 4 references for `w` (2 before), and the final code has one
load and store as before: combine folds the pair but local allocation still counts the references, so `w`'s later value
gets the higher priority and the lower register. Rule `byte_load_through_later_word_local` (decomp-repair #8099).

Failed experiments: declaration order, `u8`/`s16` for the halfword local, moving the statements (about 1,000 orders,
all 40); reusing the byte local after the loop (15: that load takes `$a1` too); `G = w;` without the mask (370).

What is controlled evidence: the scores and reference counts are measured on this one function; the reading of why
the count stays is a hypothesis from the dumps, not checked in the compiler source.
