---
title: An unused 8-byte frame in a leaf search loop comes from a word flag cleared before the loop
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 53-instruction N64 leaf (func_800345A8) that looks for the area a point is in: `found = 0; for (i = 0; i < COUNT;
i++, p++) { if (*p != 0 && inside(..)) { found = 1; break; } } return found;`, with an `s16` counter and an unsigned
count. The target has no frame; ours had `addiu $sp, $sp, -8` with nothing stored, and the flag and the counter in each
other's registers.

Why (read from the flow and combine dumps): the copied entry test is `0 < COUNT` unsigned. cse writes its 0 as the
register that already holds the word flag's 0. combine then joins three instructions, the flag's `= 0`, the `sltu` and
the branch, and has to keep the flag's set, so it re-emits it after the loads. The `sltu` pseudo keeps its use count
although nothing sets it any more, and reload gives it a stack slot. A narrow flag is not a word register, so the test
folds on its own.

The source change, and the measured result before and after (scores, the judge used):

- flag `s32`: 865; flag `s16`, `u16`, `s8` or `u8`: 0 (the app's judge: byte-identical, with `s16`)
- the rectangle test is a `static inline` with `s16` parameters returning `u8`. Returning `s32` it is 300: the byte
  return is the `move $v0,$a0` the target makes before it tests the result.

decomp-repair #6660: `record_range_test_byte_predicate` (saved best 1470 -> 465), then
`goto_else_search_loop_narrow_flag_for` (-> 0). `constant_local_narrow` already does the flag alone.

Failed experiments that would otherwise be repeated:

- `if (COUNT != 0) do { .. } while (i < COUNT);` with an `s32 h = 0` result local: no frame, but stuck at 70. The first
  test's delay slot is filled from the fallthrough; the target fills it from the branch target, as the `for` does.
- widths of the counter and of the parameters, about 1000 spellings: the frame stays while the flag is a word.

What is controlled evidence and what is one function:

One function; the dumps show the merge directly.
