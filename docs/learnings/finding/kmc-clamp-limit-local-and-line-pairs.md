---
title: kmc a clamp limit kept in a saved integer register, and a zero copy kept by cse skip blocks off
kind: finding
compiler: gcc-2.7.2-kmc -O2 -g -G0 -mips3 with -fno-cse-skip-blocks
evidence: verified
date: 2026-12-24
---

A 296-instruction camera set-up function: a float range clamp (`if (z > -1.0f & z < 1.0f) z = 1.0f;`), two
rotations through `cosf`/`sinf`, a look-at call and display-list commands. The target zeroes one float and copies it to a
second (`mov.s` in the first branch's delay slot), and keeps 1.0f in `$s0` from the clamp to the look-at call's up
vector (all six saved float registers are taken).

With the `-O2` defaults cse walks past the clamp and replaces the copy's uses with the original, so the `mov.s`
disappears (1645 from a typed rewrite). `-fno-cse-skip-blocks` keeps both (1390 before the line layout). The rest:

- `z < (limit = 1.0f)` then `z = limit;` and `limit` as the call's up vector: 990 to 0 from the lined-up source. An
  assignment on its own line before the `if` stayed at 270.
- Each rotation's two statements on one line (`a = c * y; a += z * s;`): separate lines put an extra `nop` between a
  `div.d` and the `mul.s` before a `jal` (400 to 0).

decomp-repair `range_clamp_limit_held_local`.

Failed: ternary, `switch`, `do { } while (0)` and `if/else` forms of the clamp under the default flags.

One function.
