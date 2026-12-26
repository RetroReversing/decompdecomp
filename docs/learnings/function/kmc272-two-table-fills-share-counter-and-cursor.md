---
title: Two table fills share one counter and one cursor, and start from the tables themselves (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

An 82-instruction initialiser allocates two tables of 16-byte vertices and sets three colour bytes of each record in two
loops (an N64 game). The target loads the first table's pointer into `$a2` before it stores the second table's, and
makes the biased cursor `addiu $v1, $a2, 0xe` after the loop's guard; m2c writes that bias into the source.

- `v = T; for (i = 0; i < n * 4; i++, v++) { v->r = K; v->g = K; v->b = K; }` twice, with one `i` and one `v`: 0. The strength
  reducer makes the bias to the last member itself.
- The same loops with a counter and a cursor each: 320 (both tables' pointers land in other registers).
- An `s16` counter 1144; members stored in the reverse order 900; the saved best 884.

decomp-repair rule `two_table_fills_one_cursor_for` (0 from the saved best and from m2c's draft, 2514).
