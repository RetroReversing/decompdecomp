---
title: SN GCC 2.8.1 record push: global index local, table-row subscript and a struct assignment
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 64-instruction N64 function that pushes a 0x38-byte record into a row of a table of record pointers and notes the
count in a second array of 0x6C-byte entries indexed by a halfword global. `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64`. The target copies the record with GCC's aligned block-move loop plus two tail words.

The source change, and the measured result before and after (scores, the judge used):

The saved source (730) spelled the copy as a goto loop. Exact (0, the app's judge) is plain C: `s32 slot` and `s32
round` read from the two halfword globals (the second as the first statement inside the guard), both entry fields
written as `((Entry *) base)[round].member`, the table held in a `Record **` local, and `table[sel][slot] = *record;`.
From the seed with the block move already a struct assignment (765): the round local 290, the entry pointer temp
inlined 100, the halfword global read as a record 40, the `((Record **) table)[i][j]` subscript 0 (isolated judge).

Failed experiments that would otherwise be repeated:

A local pointer to the entry (`e = &arr[round]; e->a = ..; e->b = ..;`) is worse (1090). `u16` index locals are worse
(1070, 1690). Without the table-row subscript (a `dest = *(s32 *)(sel * 4 + table) + slot * 0x38` sum) 40 to 280.

What is controlled evidence and what is one function:

One function. The block-move step alone made the seed slightly worse (730 -> 765).
