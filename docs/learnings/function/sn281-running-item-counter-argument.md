---
title: SN GCC 2.8.1 running item counter passed to the closing call (decomp-repair running_item_count_argument)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 330-instruction menu setup in an N64 game, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`: eleven
blocks `p = &items[K]; init(p, ...); p->m = 1;` and a closing call whose stack argument is 11. Symptoms of the plain
C (13100): the first flag store uses `$s3` where the target has `li $v1,1`, the item base and the name base sit in
exchanged saved registers, and `li 11` comes after the branch where the target has it before.

The source change: a counter `n = 0;` before the first block, `n++;` between each call and its store, and `n` as the
closing call's argument. Judge: 13100 -> 0. The library rule `running_item_count_argument` writes exactly this.

Failed, all with the app's judge:

- the counter passed but not stepped, or stepped only in the first block: 13100 or 13370;
- `n = 0;` at the head of the function: 14392 (it must follow the address setup, right before the first block);
- `n++;` after the store: 12985; before the call: 12865;
- `items[n]` for the literal subscripts is also exact when the store is `items[n - 1].m = 1;`, but 12985 as
  `items[n++].m = 1;`.

One function; no controlled test on other counts.
