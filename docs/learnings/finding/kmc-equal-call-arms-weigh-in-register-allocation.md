---
title: Two equal arms of a call choice leave no code but still exchange two saved registers (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 270-instruction lamp drawer: for each of three lamps, project its position and call the drawer with a level. Lamps 0 and 1
have `if (A) f(.., 200); else if (G) f(.., 100); else f(.., 0);`. The target shows only two arms for lamp 2 (200 and 0).
Written that way, every instruction is right and `$s4`/`$s5` are exchanged in 15 rows (75).

The source change, and the measured result before and after (scores, the judge used):

Lamp 2 is a copy of the other two blocks: `else if (G) f(i, 2, id, x, y, 0); else f(i, 2, id, x, y, 0);`, 75 -> 0
(`fast_judge.py`, then `compile_and_diff`). The equal arms are merged after register allocation, so nothing of the test is
left in the listing. During allocation they lengthen every life that spans the loop, and the two priorities were 0.18966
(11 refs, 174 insns) and 0.18947 (12 refs, 190 insns): `explain_regs.py` prints both, and two more instructions in the
loop make the second one win. decomp-repair rule `two_way_call_choice_as_three_way_like_siblings` makes the edit.
The library's `loop_ref_weight_fence` also gives 0, with a fence instead of source a person would write.

Failed experiments that would otherwise be repeated:

About 25 spellings that change nothing (75): the absolute difference as a ternary, as `if`/`else` or over two locals; explicit `(s16)`
casts or no prototype; the three outputs as an array or a record; `s16` locals for the arguments; `continue` guards; a
`while` loop; `return` guards in front. The table's address stepped in a statement of its own (`cam = T; cam += id;`) 1025.

What is controlled evidence and what is one function:

The edit is controlled on one function. That the merged arms are what shifts the weights follows from the priorities and
from the pass order; the dumps of the exact source were not compared.
