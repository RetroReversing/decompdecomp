---
title: Three scans of one fixed-address record, each drafted differently, are one extern record and three for loops
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 224-instruction GBA set-up function, `agbcc -mthumb-interwork -O2`: a loop counts the entries of one type, a second and
a third place an object for each entry of two types. Its saved best (1570) had survived some sixty small edits by earlier
agents; the rows left were registers (`mov r8`/`mov r9` exchanged in the last loop) and the entry of the first loop. The
draft reached the map record at a work-RAM address through a pointer local with cached bound and table, through literal
casts, and through a pointer local set inside a `while`.

The source change, and the measured result before and after (scores, the judge used):

The matched function right after it in the ROM reads the same record as `extern Map D_ADDR;` with
`for (i = 0; i < D_ADDR.header->count; i++) { if (D_ADDR.entries[i].type == K) ... }`. The same form here was 0 at the first
compile. On the saved best, one edit per loop and one for a counter byte (an extern instead of a pointer local), in the
app's judge: the loops alone 3195, 1740 and 5940; all three 1875; first two and the byte 595; all four 0.

Failed experiments that would otherwise be repeated:

- The record as `(*(Map *)0x03002180)` in the finished source: 4277. It has to be an extern.
- `sizeof(Actor)` at each use for the local `size` set before the first loop: 230.
- Neutral: word arithmetic `k * 0xB4 + base` for `actors[k]`, literal ROM addresses as arguments, a local for the call result.
- `old_agbcc` on the finished source: 2005.

What is controlled evidence and what is one function:

One function; the subsets above were each judged. The lesson for a stalled draft is to read the neighbouring matched
function's records first and to change every loop at once, since no single loop's edit helps. The rewrite is on the repair
list for decomp-repair `fixed_address_record_view`.
