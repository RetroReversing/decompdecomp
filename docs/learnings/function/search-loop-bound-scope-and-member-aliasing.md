---
title: search loop bound scope and member aliasing
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
a 199-instruction menu builder (SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64). It links a
node with the five 8-byte slot locals used by its matched neighbours, then appends entries `items[n++]` (s16 `n`) and
ends with a found-flag search over 0x5C-byte records bounded by a `const s32` global. The best m2c draft stood at 1608.

The source change, and the measured result before and after (scores, the judge used):
a typed rewrite after the matched neighbour scored 3025 at once; then, on the app's judge:
- the unfinished search written as a `goto`/`for (;;)` with `continue`, not `for (i = 0; ...)` (`-O2` rotates the latter);
- the flag global declared as an array member (`D[0]`), not a scalar: as a scalar the load moves above the stores
  through the menu pointer (1640 -> 1240);
- `(p->type ^ 2) == 0` for the `xori; bnel` pair where `== 2` compares against a `li` register (1030 -> 730);
- the player record in its own local, apart from the search pointer (30);
- the bound held in a local and the loop inside `do { } while (0)`, which swaps the flag ($t0) and the bound ($a3):
  30 -> 0. Local alone: 30. Scope alone: 425. decomp-repair rule `search_loop_bound_scoped_one_shot` (#5530).

Failed experiments that would otherwise be repeated:
`for`/`while` forms of the search (1580-2070), an inline helper for the player test (1650), `items[n] = v; n++`
(2235), `(s16)` casts on an `s32` counter (2815-3010).

What is controlled evidence and what is one function: one function. The slot locals and the list link are shared with
four matched neighbours; the loop-depth priority effect is the usual GCC 2.x one.
