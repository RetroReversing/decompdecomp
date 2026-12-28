---
title: "agbcc a list set-up whose array, not its loop bound, is in r5: the base copied in a while round a do-while"
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 35-instruction list set-up (a GBA game): it stores its seven parameters into a record, the count as a `u16`, then a
loop calls `f(&dst[i], &src[i])` for each element. m2c's draft and a typed rewrite with a plain `for` were both 50:
every instruction right, registers only. The target has `src` in `r5`, the bound in `r6` and `dst` in `r7`; ours the
bound in `r5`, `dst` in `r6` and `src` in `r7`.

**The fix.** The loop's base is a pointer of its own, copied between two loops on the same test:

```c
i = 0;
while (i < n) {
    p = src;
    do {
        f(&dst[i], &p[i]);
        i++;
    } while (i < n);
}
```

50 -> 0 (isolated judge). The form submitted, 0 in the app's judge, has the inner loop as a label and
`if (i < n) goto loop;`. The outer loop's way back is never needed and leaves no instruction.

**Why.** global.c allocates by `floor_log2(refs) * refs / live`, a reference counting its loop depth. With the plain `for`
the bound (5 references over 25 instructions, 0.40) comes before `dst` (0.250) and `src` (0.242), which live through the
whole function, so it takes `r5`. In the form above the copy lives only in the inner loop (4 references over 15, 0.53): it
is allocated before the bound and takes `r5`, the bound `r6`, `dst` `r7`, and the parameter `src`, which ends at the copy,
fits `r5` again, so the copy is no instruction.

**What failed.** `p = src;` in the same block as the stores, right before the loop: 105 (`src` then stays in `r1`). The copy inside
`if (i < n) { p = src; do { .. } while (i < n); }`: 50; with a label and `goto` for that `do`: 35. A `u16` count parameter: 110 (it
is narrowed before the first store). The nested loops without the copy: 50. A `static inline` that fills the record and
runs the loop: 50. old_agbcc and `-fprologue-bugfix`: the same scores. Three nested `do { } while (0)` round `obj->src = src;` also
give 0 (`fence_solver.py`, `fence_depth_plan`), but they do nothing in the program.

One function. decomp-repair's rule `thumb_loop_base_copied_in_outer_while` makes this child, from the draft (50 -> 0) and from
the typed rewrite (50 -> 0).
