---
title: KMC 2.7.2 -O2 steps that closed large game functions (index local, row address, returned zero, dead accumulator)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

An N64 racing game's overlays, functions of 178 to 1103 instructions, all with the default profile
(`-G0 -mips3 -mgp32 -mfp32 -O2`). Each step below was the last or nearly the last one before 0.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge`, the finished C with only that step undone against the finished C:

- Pool slot by a short global count. `rec.m = &POOL[G++];` reads the count `lhu` with a shift pair. The target reads it
  once with `lh` and stores the stepped value from the same register: `{ s32 i = G; rec.m = &POOL[i]; G = i + 1; }`.
  2745 -> 0 (335 instructions, two sites).
- Elements of a row moved one place. `T[v].e[i - 1] = T[v].e[i]` folds the table's symbol into each element address;
  `(&T[v])->e[i - 1] = (&T[v])->e[i]` keeps the row's address as one value ahead of the loop. 1555 -> 0.
- A comparison loop over `A[k + j]` and `B[j]`: the target steps a pointer to each. `j++, k++` with `A[k]`. 645 -> 0.
- `addu v0,zero,zero` far above the return, among a display list's stores: the function returns 0. A void draft gives
  `v0` to the stores and every register after it differs. 845 -> 0.
- `(s32) (t * k) + x` stored as a halfword against `(s16) (t * k) + x`: two registers. 10 -> 0.
- Loops in the target that count up and do nothing (`addiu; slti; bnez`): a dead accumulator of two additions in the
  body (`f = f + a - b`, `f` never read). An empty body is deleted or counts down.
- `m = (s + m > K) ? 255 : (u8) (s + m)` with `m` a member: naming the member again in the condition makes GCC build the
  value in a temporary and store once after the join.
- A frame 16 bytes too large for the locals the code uses, everything else exact (18, all stack): an unread `f32 v[3]`
  beside three matrices. This is a guess at an unused vector: only its size shows in the code.

The first five are decomp-repair rules: `address_of_postinc_subscript_index_local`, `element_shift_through_row_address`,
`compare_loop_start_plus_counter_two_steps`, `void_returns_zero_at_end`, `truncated_product_halfword_first_in_sum`.

Failed experiments that would otherwise be repeated:

- The pool count as a one-member record with the step inside the subscript: 4294. With the step as a statement of its
  own after the store: 2869 (the count's address goes into a register and is read twice).
- The two matrix set-ups of the pool case as one `static inline` with the scratch matrices inside: a smaller frame, and
  the arguments are no longer held in saved registers.
- Swapping the operands of the comparison loop's test, or declaring its indices in another order: no better. What
  finished it (55 -> 0) was clearing the array afterwards with the start index `k` in place of `j`.

What is controlled evidence and what is one function:

Each before and after pair is controlled: one edit in otherwise identical C. Whether the step helps in a function of
another shape is not shown; each was seen in one function.
