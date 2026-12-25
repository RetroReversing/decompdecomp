---
title: IDO 5.3 -O2 radar drawer: the reduced cursor takes $s1 before the counter only in a guarded do-while whose if ends in continue (3000 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 149-instruction N64 mission radar drawer (`aero-fighters-assaul` `drawMissionRadar`, was `func_80311EA8`): it sets up two
matrices, then walks a word array in its parameter's record and draws an icon for each entry nearer than a fixed distance.
Recorded under `ido-7.1` with a best of 3000. The 5.3 sign is a byte flag masked into a temporary and moved back
(`andi $t2, $s3, 0xff; jal; move $s3, $t2`). The best scored 3000 under 5.3 too.

The source change, and the measured result before and after (scores, the app's judge):

Typed C written from the target, under ido-5.3:

| Edit, in this order | Score |
|---|---|
| typed records, `for` with a `continue` guard, `if (a < b) { flag = 1; }`, the distance as an extern | 1955 |
| the distance as the literal `4575.0f` | 882 |
| `u8 flag; flag = a < b;` (the mask and the move) and the vtable offset first in its sum | 152 |
| three unread words between the named frame slots | 135 |
| `i = 0; if (p->count > 0) { do { if (p->ids[i] != K) { if (..) { .. } continue; } } while (++i < p->count); }` | 0 |

The last 135 points were one permutation of `$s1..$s4`. `passes.py --toolchain ido-5.3` shows why: uopt colours by
priority, (loads + stores, x10 a loop level) / size, and size grows by one for every four blocks
(docs/learnings/finding/ido-uopt-register-priority-and-order.md). In the `for` the counter (10.25) and the reduced cursor
(7.75) both have size 4. The target needs cursor, counter, flag (10), parameter (8.86). An empty `if (x == K) { } else if`
gives that order (cursor 10.33 with size 3, counter 10.25 with size 4), but then the count is loaded on every path
(705). The guarded do-while with the trailing `continue` gives the exact registers and the held count together.

From m2c's untouched draft the library gets there alone: 9044 -> 6231 -> 4471 -> 3054 -> 1815 -> 736 -> 610 -> 137 -> 17 -> 15 -> 0
(decomp-repair #5666's six rules with `void_call_float_return_inline`, `float_literal_global` and `ido_sp_declaration_order`).

Failed experiments that would otherwise be repeated:

- In the `for`: 78 of 216 combinations of empty arms, `continue`, `goto next` and one-pass fences stay at 135; 110 at best.
- The cursor as a local (`p = ids; p++`): 492. A second read of the element, dead or tested: 135 to 1440.
- `do { .. i++; } while (i < n)` without the `continue`: 135. `i = 0` inside the guard: 40.
- `s32` or `u8` for the flag's type, `|= 1`, `++`: identical code while the flag is set in an `if` (877).

What is controlled evidence and what is one function:

One function. The scores and priorities are measured; the exact source's listing has the predicted order (cursor 10.33 `$s1`,
counter 10.25 `$s2`, flag 10 `$s3`, parameter 8.86 `$s4`). Why the `continue` shortens the cursor's range is inferred.
