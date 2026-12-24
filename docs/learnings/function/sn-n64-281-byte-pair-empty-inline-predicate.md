---
title: a two-byte "record is empty" flag is an inline predicate
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 121-instruction menu builder (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): two
counted loops, the second skipping records whose first two bytes are both zero and appending the rest to a table.

Written from a matched look-alike (71% similar) it was exact with its `static __inline__` "both bytes zero"
predicate and record-array subscripts. Controlled, one change at a time from the exact source:

- m2c's if/else flag (`flag = 0` or `flag = second == 0`, then `if (0 == flag)`): 15. decomp-repair rule
  `m2c_byte_pair_empty_inline_predicate` turns it back into the predicate (0).
- the predicate written directly as `a != 0 || b != 0`: 610.
- `for (i = 0; i < N;)` for the look-alike's `count = 0; i = count; while (1) { if (i >= N) break; ... }`: 470.
- passing the table's address to a callee that takes only the object: 30; the `lui` left in `$a1` is a temporary,
  not an argument (family `callee_arity_trim` does this step).

The untouched m2c draft stood at 2486 and no single library child of the first 400 improved it.
