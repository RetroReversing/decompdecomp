---
title: KMC GCC 2.7.2 -O2: two effect-slot spawners with an inlined free-slot search, field loads placed by the source, and equal arms that rank a parameter
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbouring N64 functions (442 and 422 instructions, their own profile, no change) that claim a slot of 0x2C bytes in a
global table and fill it in. Both use one `static inline Slot *getFree(s16 *out)` (three calls in the first, two in the second):
a `for` over the table that breaks on a free or reusable slot, `return NULL` at the end, `*out = i; return &T[i];`. Judged with
the app's judge (`fast_judge`); both last sources were confirmed by the app: matched. Saved bests before: 17616 and 19185, m2c's
drafts.

First function, from a rewrite that compiled at 5949:

| edit undone | score |
|---|---|
| the id field read into a local before each run of stores, now read where it is stored | 1805 (1485, 930 and 1070 with one of the three put back) |
| the flag tested `if (!first) { .. } else { first = 0; }`, now the other way round | 1475 |
| `p1.z = z + 6400; z += 6400;` together before the other stores, now stepped at the end | 1081 |
| `s16 first`, now `s32` | 786 |
| `if (a == NULL) { return -1; }`, now the rest nested | 540 |
| one of the two id locals shared by both runs | 20 |

The load stays where the source has it because `sched.c` does not move it over stores through another pointer: a load at the head
of a run whose value is stored at the end means a local, not a late read.

Second function, from a rewrite that compiled at 6180:

| edit undone | score |
|---|---|
| the zero store in each of six chain arms written in both arms of `if (arg4)` | 4160 |
| the float field's address in a pointer set before the if/else, and the `s16` divisor in an `s32` local | 1120 |
| only the pointer missing | 310 |
| the pointer set inside the arm that uses it | 120 |
| the colour bytes as `u8` (`addiu 0xFF`), now `s8` (`addiu -1`) | 890 (measured on an early source) |

- The six arms end in the same five stores and are written out in full, not joined by a `goto` (a shared tail gives other saved
  registers: the best such source stopped at 1415).
- `if (arg4) { d->c = 0; } else { d->c = 0; }` leaves no code: the arms are merged after registers are given out. It moves the
  parameter's saved register from `$s6` to the target's `$s3` (3 references become 9 in the allocation dump) and changes which arm
  the repeated colour is jumped to. It is a stand-in: what the source tested there is unknown. On a source otherwise 120 away,
  `arg4 == 1` in its place gave 1500 and `arg4 > 0` 1440 (120 when the parameter is `u16`). An empty `if (arg4) { }`,
  `arg4 * 0`, `arg4 & 0`, `arg4 - arg4` and `arg4 = arg4;` do nothing (4160); `arg4 = 0; d->c = arg4;` is worse (5235).
- `do { .. } while (0)` round parts of the tails ranks the registers too but never gave the target's order (best 1690 of 32 forms).
- `addiu $a2, $s1, 0x20` in the slot of the branch to an arm, with `swc1 $f0, ($a2)` a few blocks later, is a pointer set before
  that `if`.

Library: decomp-repair #7283 (eight new rules, two extended) and #7290 ("store-run order and a fenced successor
local", three) have a rule for each step it lacked. With them and the older families the first function's draft goes from 17616
to 0 in about 25 steps, each run by hand or by a chain in turn; no single unattended search was run from the draft. On the second
only the finished source without its edits was tried, not the draft.

Controlled: every edit undone alone (the tables), each rule run on the source without its edit and on the finished source (no
child). Two functions of one game.
