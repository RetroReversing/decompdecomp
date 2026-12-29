---
title: agbcc: a row's address formed before its guard, and an allocator whose handles need no conversion
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: the level allocator of a GBA platformer, 482
instructions, `agbcc -mthumb-interwork -O2`, saved best 18705. It calls one allocator fifteen times, stores each handle
in a global, adds the size to a total and reports a null result.

The source change, and the measured result before and after (scores, the judge used): written once from the listing with
typed records (the project's judge): 13425. Then two edits.

1. **`bl f; ldr r1, =G; str r0, [r1]` where ours loads `=G` into a saved register before the call.** The callee was
   `void *f(s32)` and the globals `Obj **`, `Foe **`, ...: the conversion makes the call an operand, so agbcc forms the
   destination first. With the callee and the globals of one type (`void **`) nothing converts and the call comes first
   (13425 -> 2555). A `void *p = f(n); G = p;` local gives the late load too, but adds a copy of r0 (13750).
   decomp-repair rule `thumb_allocator_result_handles_untyped`; the opposite is `thumb_stored_result_callee_void_pointer`.
2. **`adds r2, r0, r5` (the row's address) in front of a guard on another member of the row, and `ldrh r0, [r2, #0x14]`
   after the branch.** `table = T; row = &table[i]; if (T[i].data != 0) { G = f(row->count * size);` (2555 -> 0).
   `row = &T[i]` alone is 350: the table's address is then loaded after the index. decomp-repair rule
   `thumb_guarded_row_address_before_test`.

An empty test in front of the guard (`if (T[i].count != 0) { }`) is byte-identical as well: its load is deleted before
the first cse pass and only the address stays. So the original probably had a test there whose body compiled to nothing;
the pointer form has no dead statement and is what was submitted.

Failed experiments that would otherwise be repeated, all for point 2: `count = T[i].count;` before the guard (the load
stays there, 8375, `const` table or not), the product before the guard (2710), `&T[i].count` (10460), and tests the
front end folds (`count >= 0`, `count != 0xFFFFF`: no change).

Seen in the same function: sizes held in locals (`size = sizeof(Obj);`) are what keeps `muls` and `size * 5` as shifts of
a register, and the target reads its size local unset on one path (a room type its test does not list). C with the same
hole is what matches.

What is controlled evidence and what is one function: each edit was judged alone; both rules were run on the C before
their fix and gave these scores. One function.
