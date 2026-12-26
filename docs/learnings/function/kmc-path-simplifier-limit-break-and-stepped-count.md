---
title: A path simplifier whose draft lost the limit's break (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 145-instruction pass over a list of grid cells that keeps the corners a line walk cannot see past. Saved best 1952; a plain typed
rewrite was 210 at the first compile and 0 with the minimum spelled the other way round.

- The saved best was another program: its test on the output's size ended in `continue` after the same steps as the fall-through, so
  nothing stopped at the limit. The target's branch leaves the loop: `if (j >= MAX - 2) { break; }` (1952 -> 1425).
- `out[j++] = p[i]; o->n = j;` at the end, not `out[j] = p[i]; o->n = j + 1;` (625 -> 0 as the last step).
- One counter for both loops, both `for`, the elements by subscript.
- The minimum: `p->n = (p->n < MAX) ? p->n : MAX;` or a local cut by an `if` are exact; `(p->n > MAX) ? MAX : p->n` 105,
  `(MAX < p->n) ? MAX : p->n` 210, `if (p->n > MAX) { p->n = MAX; }` 320.

decomp-repair #6681 (`limit_arm_continue_as_break`, `last_append_count_from_stepped_index`), then shipped families: 1952 -> 1425 -> 810 ->
410 -> 190 -> 0.
