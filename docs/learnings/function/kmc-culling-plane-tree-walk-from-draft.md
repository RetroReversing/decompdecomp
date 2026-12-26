---
title: A plane-tree walk that culls children by distance, exact from typed records and from m2c's draft
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 229-instruction N64 splitting-plane tree walk: a `switch` on the node's axis (`beq`, `slti`, `beql`), a leaf that
draws or queues a model, and for two axes four tests that may drop a child before the nearer one is walked first. The
saved best (8075) and m2c's draft (10125) are `goto` ladders with `negu; and` masks and two `bltz` arms a distance.

**What matched.** Written once from the assembly with the node record of the matched sibling walk (`a`, `b`, `s16 axis`,
`s16 limit`), exact at the first compile in the app's judge (8075 -> 0):

    if (z >= node->limit && ABS(z - node->limit) > maxDistance) a = 0;
    if (z <= node->limit && ABS(z - node->limit) > maxDistance) b = 0;
    if (z <= node->limit && side == 1) b = 0;
    if (z >= node->limit && side == 2) a = 0;

- `bltz` with a `slt; bnel` in both arms, the same limit in each, is one test of the `ABS` macro: GCC threads the
  conditional into the compare.
- `xori k; sltu; negu; and` on a pointer is `if (side == k) p = 0;` (the store-flag form); the masked C is the same code.

**One edit undone in the finished source** (isolated judge, each alone):

| edit | score |
| --- | --- |
| the difference in a local, `d = z - limit; if (ABS(d) > max)` | 8920 |
| the same as `if (d >= 0) { if (max < d) .. } else { if (max < -d) .. }` | 6895 |
| `side == 1` tested without the second `z <= limit` | 1370 |
| the second child swapped through the first's local, not one of its own | 880 |
| the stack parameter `s32`, narrowed at each read | 710 |
| `default:` without `case 2:` | 350 |
| `ABS` with `< 0`, masks for the `== k` tests, casts for the record, `& 0xFF` on the `u8` callee | 0 |

**From m2c's draft** the library now gets there alone: `m2c_plane_tree_walk_goto_picks_switch` 5160,
`m2c_integer_abs_over_limit_goto_arms` 1195, `delay_slot_duplicate` 190, `m2c_stack_parameter_halfword_reads_s16` 0
(decomp-repair #7058). In the default pick, the arm m2c prints last must come first (`if (y < limit)`), or the first
case's pick is not merged into the second's (710 instead of 0 after the other steps).

Controlled: the table and the chain, on this one function. Hypothesis: that a stack parameter whose every read is
`(s16) argN` is always `s16`; a word parameter the source casts itself would read the same.
