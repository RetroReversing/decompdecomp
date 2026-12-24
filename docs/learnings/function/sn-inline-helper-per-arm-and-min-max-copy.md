---
title: Inline helper called in both arms, and a value copy before a min/max pair (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 150-instruction N64 score-difference panel (a virtual call guard, a minimum/maximum scan, a fill of an s16 array and
a text per entry), built with `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source changes, judged by the app (the exact source scores 0):

- `while (1) { if (i >= n) break; ...; i++; }` for every loop, against `for`: 5745 -> 3145.
- The text buffer is a member of the pointed-to card, not of the outer record.
- Each `if`/`else` arm running its whole tail, against one tail after the join: 3345 -> 1205.
- A copy of the value before the running minimum and maximum (`other = v; if (v < lo) lo = v; if (hi < other)
  hi = other;`): 1205 -> 905 (decomp-repair `min_then_max_value_copy`). The target shows it as `beqz; move a2,a0`.
- A counter of its own for the first loop: 905 -> 825.
- The arm tail as a `static inline` helper taking the card and an `s16` difference, called in both arms: 395 -> 0. It
  fixes which walked pointer takes which saved register and loads the table entry after the subtraction.

Failed: a ternary, an inlined MAX and a second read of the member for the minimum/maximum (no change); a local
assigned before the helper call (395); the helper's parameters swapped (395).

One function: controlled edits on one source, not tried on a second function.
