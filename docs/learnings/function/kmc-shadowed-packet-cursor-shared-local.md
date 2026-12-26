---
title: A packet block's own cursor under a cursor two other blocks share, back to the one local
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: shadowed_block_pointer_outer_local
---

A 246-instruction N64 text overlay with three display-list packet blocks. Two write through the function's `Gfx *gfx;`; in the
saved best the third declared a `Gfx *gfx` of its own. Only that block differed, in registers: the target has the cursor in
`$a1`, the packet pointer in `$v1` and the constant in `$a0` (as in the other two blocks), ours `$v1`, `$a0` and `$a1`.

The source change: `{ Gfx *gfx = *(Gfx **) arg0; ... }` -> `{ gfx = *(Gfx **) arg0; ... }`. 40 -> 0, confirmed by the app's judge.

Why, read from the allocation dump: the shared `gfx` is in global.c's table (10 refs, 18 live, given `$a1`: it is live with
`$v0`, `$v1` and `$a0`), while the third block's shadow is not there: it lives in one basic block, so local-alloc placed it with
that block's other temporaries. So when one of several like blocks differs only in registers and the others agree, compare the
scope of its locals before spelling variants.

decomp-repair rule `shadowed_block_pointer_outer_local` (#6372) makes this child from the saved best.

Failed: `prove_chain.py --families all` stopped at its cap of 400 judged children (of 2264) with none better than 40.

One function; two small controls show only that the rule takes a legal shadow and refuses a later read of the outer local.
