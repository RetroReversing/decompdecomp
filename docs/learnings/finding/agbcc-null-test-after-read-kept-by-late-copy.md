---
title: agbcc drops a null test after a read, and a late copy keeps it
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-29
---

A GBA first-fit allocator of 84 instructions, `agbcc -mthumb-interwork -O2`: the target reads `ldr r0, [r3]` in its first
block and still has `cmp r3, #0; beq` in front of the walk, after an early return. Every spelling of the test on the
parameter itself lost those two instructions (four earlier sessions, about 40 tries, stopped at 1110).

`delete_null_pointer_checks` (gcse.c, run before and after cse) removes an `==`/`!=` test against zero of any register that
every path has already read or written through at offset 0; other offsets don't count. The walk needs a cursor of its own,
copied after the early return:

```c
if (first->addr != 0) { gap = first->addr - base; } else { gap = 0; }
if (gap >= size) { ..; return node; }
cur = first;
if (cur != NULL) { do { next = cur->next; .. } while (next != NULL); }
```

Before cse the copy is a fresh register. After it, the cursor outlives the parameter in that block, so cse makes the cursor
the canonical name and the test stays on it; both still get `r3`. That is read from the compiler source and this result,
not from the pass dumps. The missing test also hid a second row: without its label the compiler knows `next` is 0 below the
loop and stores that register for `NULL` where the target has a fresh `movs r0, #0`.

Measured (app judge): the typed rewrite walking the parameter 370; with `gap = 0` in an else arm 310; with the late copy
too 0. The late copy alone 60 (the `movs r1, #0` order, closed by the library's `sink_zero_initialization`). From the
word-typed draft: 1110, the copy 650, then the library's `frame_copy_local_fold` 0.

One function. decomprepair rule `thumb_null_tested_pointer_walk_copy` (decomp-repair #7893) writes the copy.
