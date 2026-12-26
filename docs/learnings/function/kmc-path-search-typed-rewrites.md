---
title: Four path-finding functions written from the target with their matched neighbours' records
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four functions of one N64 path-finding file, beside neighbours already matched: a nested ring search over grid cells (264
instructions), a loop that nudges route cells away from walls (181), a path follower with float distance tests (284) and a best-first
search over linked nodes (381). KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, the default profile of all four.

All four saved bests were m2c drafts in the thousands. Writing plain C once from the target with the neighbours' records was closer at the
first compile each time, and exact after a few edits. Isolated judge, then the app's:

- Ring search: 6465 -> 515 typed (u16 counters, bounds and cell index) -> 40 with guard returns -> 0 with the upper clamp written
  `W - 1 <= x + r ? W - 1 : x + r`. `x + r < W - 1 ? x + r : W - 1` puts the two operands in each other's registers (`addu $a0` / `addiu
  $a1` swapped), four times.
- Route cleaner: 4405 -> 3100 typed, with the cell test as a `static inline` of two `u16` -> 0 with `pt[i]` for `*pt; pt++`
  (finding gcc272-subscripted-store-lets-scalar-globals-hoist).
- Path follower: 8546 -> 2780 -> 0. A squared distance under a limit is a `static inline u8` predicate (`c.lt.s; bc1f; j; li 1; move 0;
  andi 0xFF; beqz`), and the arm the target places first comes first in the C.
- Best-first search: 13408 -> 5155 -> 3400 (the `g` sum written above the inlined `sqrt`, whose fallback call ends the block) -> 1360 (three
  early returns; `depth` stored before the byte `gen`) -> 205 (the insert loop compares with `n->g + n->h` directly, no local) -> 0 (order of
  the member stores before the flag byte's update).

Drafts that were wrong programs, so no spelling could close them: a byte map read as a word (`lbu` in the target), halfwords read as
`*(f32 *)(s32 *)`, a `u16 *` cursor stepped by 2 for `addiu r, r, -0x2`, a halfword stored through `s32 *`.

Failed: retyping the masked counters `u16` in the ring search's draft without rewriting its loops, 5300 -> 5890 (all masked locals: 11512);
one shared `goto fail` in the search instead of early returns, 5155 -> 5850.

One case each. The search has a fifth parameter nothing reads (the caller passes 3) and returns the buffer pointer on success, which its only
caller drops: both are read from the target, not known from a source. decomp-repair #6745, #6757, #6771, #6778 and #6780 carry the
reusable steps as rules.
