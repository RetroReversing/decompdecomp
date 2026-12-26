---
title: an inlined function that fills a record on its caller's frame, and one that returns a narrow local
kind: finding
compiler: KMC GCC 2.7.2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: `-G0 -mips3 -mgp32 -mfp32 -O2`, two functions of one game whose
matched neighbours are inlined in them (`app/twin_inlined.py` finds those). Scores are the app's judge.

1. A `void` function that fills a 0x90 byte record, inlined at the head of a 188 instruction caller. m2c's draft has the record's words as five
   arrays (`sp10[7]`, `sp30[7]`, ...), and none of them is what the function takes.
   - Saved draft 4161, fitted 3497, no call proposed. One local of the matched function's record type, `&rec` passed, the arrays read as words
     of it: 2675.
   - A member the draft copies word by word from another array, as one record assignment: 965. GCC moves a record through general registers
     and the words of a float array through float ones.
   - Then the library's `guard_tail_return_hoist` and `param_loop_carrier`: 635.
2. A search loop with an `s16` counter, `return i;` from an `s32` function, inlined twice in a 147 instruction caller.
   - Copies as matched: 2655. With the copies returning `s16` and the local that takes the result `s16` too: 280. Then the library's
     `asm_byte_table_deref_width` (80) and `statement_slide` (0).
   - Inlined, an `s32` result is a new value extended at each return; the target keeps the counter itself.

Failed experiments that would otherwise be repeated:
- Taking the first thing a paired instruction says about an argument: the first pairs of a run are the least sure ones, and case 1 was called
  with the wrong three arguments (7477). What most pairs say is right.
- Counting only runs of three instructions or more as alike: case 1 has 95 % of the function's instructions in order and 77 % in such runs.

What is controlled evidence and what is one function: one function each. Of 514 open functions of seven games the change touched the proposals
for eight: one came closer (4962 to 3023), the others did not move.
