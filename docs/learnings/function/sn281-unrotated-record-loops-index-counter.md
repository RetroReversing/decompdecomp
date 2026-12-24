---
title: SN GCC 2.8.1: record loops unrotated as while(1) with a top break, a table walked by an index counter
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 119-instruction function with three loops
over record arrays (fill one record per entry of a count, add the unused table rows, pad to 100). The first two loops,
and the search inside the second, test at the top and jump back with `j`; the third is rotated. The address range's
compiler was KMC GCC 2.7.2, but the function is exact under SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64` (per function).

The source change, and the measured result before and after (scores, the judge used): a typed rewrite replacing a
decompiler draft full of `goto`s (saved best 3090 under KMC), scored with the app's own judge:

- `for` loops and a pointer walking the table (`p < &table[7]`): 5176.
- The same loops as `while (1) { if (i >= n) break; ...; i++; }`, pointer walk: 715.
- `for` loops with the table indexed by a counter: 5366.
- `while (1)` loops with the counter `k >= 7` and `table[k]`: 0.

The third loop is a plain `while (i < 100)`. A flag local (`show = a == 0 && b == 2; if (show)`) is needed for the
`sltiu` / `beql` pair (without it 1150).

Failed experiments that would otherwise be repeated: the pointer walk with the element address assigned inside the
index loop (`p = &table[k];`) stays at 925 after the loops are unrotated; the uses must be `table[k]`.

What is controlled evidence and what is one function: one function. Library path: `for_loop_test_at_top` applied
twice (one application does not reach a loop nested in another it rewrote), then `array_cursor_counter`, then
`element_address_bound_as_index_bound` (715 -> 630 -> 0 from the pointer-walk source).
