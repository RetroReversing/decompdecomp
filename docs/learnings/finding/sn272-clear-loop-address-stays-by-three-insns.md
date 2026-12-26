---
title: A clear loop's table address stays in the outer loop only when loop.c's count beats its lifetime, by a few insns (SN GCC 2.7.2)
kind: finding
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 184-instruction N64 game loop, `for (;;)` with a run of cleared globals, a loop that clears
a table of 28 halfword pairs, and a save-retry loop. One pair of rows was left (score 10): the target forms the table's
address as `lui $v0; addiu $v1, $v0`, ours as `lui $v1; addiu $v1, $v1`, because loop.c hoisted ours out of the outer loop
and reload formed it again.

The two edits, each still 10 alone, 0 together (confirmed by the app):

- the clear loop as `i = 0; do { T[i].b = 0; T[i].a = 0; i++; } while (i < 28);`, not a `for`;
- the retry loop's `i = 2; if (r < 0 && ask(-r) > 0) i = -1;` as three arms: `if (r >= 0) i = 2; else if (ask(-r) > 0) i = -1;
  else i = 2;` (the shape a matched function of the same game has for the same prompt).

Why, from the `loop` dump and `move_movables`. A register moves when `threshold * savings * lifetime >= insn_count`.
`threshold` (61 here, worked out from which registers move) is halved by a call in the loop and drops by 3 for each register moved; `insn_count` doubles for each
candidate an inner loop already moved, whether or not it then moves. The address is a `%hi` and a `la`. The `%hi` is moved,
but nothing uses it: moving the `la` out of the inner loop writes a new `%hi`. So only the `la` decides, after two
doublings and six moves (threshold 43):

| Clear loop | Retry loop | `la` lifetime | Insns | Test | Score |
| --- | --- | --- | --- | --- | --- |
| `for` | preset | 14 | 139 | 602 >= 556, moves | 10 |
| `for` | three arms | 14 | 142 | 602 >= 568, moves | 10 |
| `do/while` | preset | 13 | 139 | 559 >= 556, moves | 10 |
| `do/while` | three arms | 13 | 142 | 559 < 568, stays | 0 |

A `for` has one more note (the loop's virtual top) than a `do/while`, and the lifetime counts notes. So when a hoisted
address is the last difference, work out this product first. A few insns anywhere in the outer loop, or one note in the
inner one, can decide it.

What did not help: a pointer walk (one doubling fewer, so a flag's `%hi` and a -1 are hoisted instead), and the declared
types of the cleared globals. A grid of scalar, array and record types with plain stores in two orders and both clear
loops (648 candidates) gave 1170 at best: a plain store's address is too short-lived to be hoisted, so the one chain of
zeros is needed whatever the types are.

The match also passes a second argument to a callee that ignores it; without it, 70.

decomp-repair rule `clear_loop_do_while_and_retry_preset_arms` (10 -> 0). The earlier attempts are in
[the experiment](../experiment/sn272-zero-chain-and-clear-loop-base-hoist.md).
