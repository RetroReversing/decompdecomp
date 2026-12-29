---
title: sn281 pow and overlay slot typed rewrites (inline exp, indexed cursors, default-then-chain picker)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Three South Park: Chef's Luv Shack functions, each written once from the target with typed records and judged by the
app. Each one is a single function.

1. A double `pow` (245 instructions, `-mfp32`), saved m2c draft 2514. Its body reads a literal pool in the order
   DBL_MAX, -DBL_MAX, then every literal in code order, with equal values repeated: cc1 keeps the two DBL_MAX values in
   its own `.rdata` pool and GAS makes one literal for each `li.d`. So the doubles are float literals, not
   `*(f64 *)0x13A138` reads.
2. A loop over overlay slots (86 instructions, `-mfp64`), saved 2635 under KMC 2.7.2. The function was SN GCC 2.8.1.
3. A loop that loads each overlay slot (226 instructions), saved 2701.

The source change, and the measured result before and after (scores, the judge used):

1. The exponential is a `static inline` helper used by all four `pow` paths (the compiler cross-jumps the copies into
   two). The path with `x < 0` and integer `y` assigns `a = mathLog(-x) * y` once and returns `-mathExp(a)` or
   `mathExp(a)`; a separate local for the remainder `y - n * y`. `a * log2(e)` is stored in the helper's own `z`,
   which is reused for `g * g` (30 -> 0; a new local `t` scores 30). decomp-repair `disjoint_local_merge` finds that
   last step.
2. `table = slots[i].tables[j];` then `table[k].member` in the inner loop: 0. A pointer stepped with `img++` gives two
   induction pointers (1688-1978). `typed_record_loops`, `header_cursor_field_index` and
   `for_header_cursor_to_element_at_head` each make the step from those forms.
3. A `size = slot->info->size;` local for the three uses; the format picked by `fmt = -1; if (...) fmt = K; else if ...`
   written as a `static inline` function, or as a shadowing block local copied out once (1265 -> 0, decomp-repair rule
   `default_then_constant_chain_block_local`); the loop counter declared before the buffer handle, which swaps their two
   stack slots (7 -> 0, `allocation_lever`).

Failed experiments that would otherwise be repeated:

- The `pow` helper's product in its `p` or `g` local (5395, 140), or in `xn` (80).
- The picker assigned straight to `fmt` in place, with the same size local and declarations: 1265.

What is controlled evidence and what is one function:

All are one function each. The judge is the app's (`fast_judge.py`, then the app's verdict).
