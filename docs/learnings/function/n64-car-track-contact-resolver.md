---
title: N64 car against track contact resolver, 869 instructions
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

An 869-instruction N64 routine: it tests a car's four corner paths, then its four edges, against the track's hulls and
answers the nearest hit. Written once from the target with typed records: 2997 at the first compile, 0 after five edits
(fast_judge, then the app's judge). Its one double constant (-0.707) was checked against the ROM's bytes.

1. A local set from `T[k].node` inside the `if` that tests `T[k].node`, not before it (`beq $s1, $v0; move $s0, $v0`).
2. A vertical step with no contact-normal term in the sum (the draft had one by symmetry with the other axes).
3. Two similar tails, each filling `from`, `to` and flags before a `break`. In the first the target stores `from`
   before `to`, in the second `to` before `from`. Written alike, GCC cross-jumps them: 2741 -> 528 with both turned
   round, and 400 with only the first turned round.
4. A `u16` and an `s16` member stored before two float members, not after them: 400 -> 280.
5. The two small tables of wheel signs declared `const` (`extern const s32 T[];`): 280 -> 0. A plain table read through
   a varying index must stay below the earlier halfword store to a record; a read-only one may not conflict with any
   store (`true_dependence`, `RTX_UNCHANGING_P`). The library's `const_extern_read_table` offers this step.

Without step 5, all 24 orders of the four member stores stop at 280 or more: a store that seems to be in the wrong place
in every order is a reason to ask whether the load beside it is from a constant table.

An array indexed `T[i]` whose symbol looks 0x78 too low in the listing (`%lo(T - 0x78)($at)`) shares its induction
variable with a member array at offset 0x78 of a record. Declare the real table and index it.

One function.
