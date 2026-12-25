---
title: IDO -O2 HUD marker drawer: typed rewrite, and one pointer local reused by every scan and call
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1351-instruction drawer of target markers in an N64 flight game, IDO 7.1 `-O2 -mips2`. For each of several lists it
projects an object to the screen, scans up to four locked ids for it, starts or clears its lock timer, computes a size
and draws one or two icons. The block is written out five times, each scan unrolled four times behind a peeled loop.
Best before: 93946, m2c's draft, released by several agents as too large.

The source change, and the measured result before and after (scores, the judge used):

Isolated `fast_judge` at each step, the app's judge at the end (byte-identical).

1. Written once from the target: two records, `w->list[i]` elements, a `for` for each unrolled scan, macros for the
   repeated block, locals in the order of their stack homes: 18827 at the first compile, 11942 with the real float
   constants read from the ROM.
2. Each scan first assigns the element to a pointer local and compares that:
   `if (kinds[j] == 1) { obj = w->list[i]; if (obj == ids[j]) { mode = 0x72; } }`. 12062 -> 8710. The sign: the target
   loads the element into `$a2` in each unrolled copy, ours into a `$tN`. Two of the loops compare the element directly
   (`ids[j] == w->list[i]`, the id loaded first) and show `$tN` in the target too.
3. A loop that keeps its element in a saved register uses a second local: 8710 -> 4302.
4. The same `obj` holds everything else the target has in `$a2`: the method table of a virtual call, the element of the
   35-entry loop, the argument of the in-range test in two blocks. Alone 2765 -> 2750, 2360 and 2745.
5. After `obj = E;` the next call is given `E` again and a later one `obj`:
   `obj = E; if (K < f(E) && g(a, b, obj, ..))`. With `f(obj)` the value sits in `$a3` and is moved to `$a0`. With
   steps 6 and 7: 2125 -> 470.
6. The scaled difference is taken in the local first, `v = t - s; v = 8.0f - 32.0f * v;` (50, register rows of the
   `sub.s` and the `mtc1`; decomp-repair rule `scaled_float_difference_in_place`).
7. `if ((mode == 12) ? 1U : 0U)`: with signed constants the 1 comes from the saved register a loop keeps it in
   (`move $v0, $s3`), not from `li $v0, 1` (200; decomp-repair rule `flag_ternary_unsigned_constants`).
8. `node = E;` above `if (E != NULL)`, so that the copy fills the branch's slot (470 -> 10), and `p->me != &w->v` for
   `&w->v != p->me`, which exchanges the `beq` operands (10 -> 0).

Failed experiments that would otherwise be repeated:

- `kinds[j] == 1 && (obj = E) == ids[j]` in one condition: 9055 against 8710 for the nested form.
- The float difference in the start time's own local (3785), as `(t - s) * 32.0f` (no change), `/ 0.03125f` (4515) or
  factored, `(0.25f - (t - s)) * 32.0f` (5805).
- The order of the pointer compare written round while its address was still in `$a3` changed nothing (2125); it
  works only once step 5 is in. The same with `(s32)` casts on both sides: only the order counts.

What is controlled evidence and what is one function:

One function. Steps 6 and 7 were also measured alone, by undoing only that edit in the matched source (50 and 200). The
unused fourteen-word array at the end of the locals only sizes the frame. Macros stand for the repeated blocks; whether
the original had macros or copies can't be told from the code.
