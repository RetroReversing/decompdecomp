---
title: a free-slot search written out twice was one static inline finder, from m2c's draft in four rule steps
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 197-instruction N64 function (func_80039374) that claims
two free entries of a 44-byte record table, fills both and returns the first one's index. The target has the same loop
twice (`lb; beqz; nop; lbu; beq; nop; addiu; slt; bnez`), the first storing its index through a register that holds a
frame address (`addiu $a3, $sp, 0x10; ... sh $a0, 0($a3)`), the second straight to `0x12($sp)`; three-halfword records copied with
`lwl; lwr; lh; swl; swr; sh`; and a last field copy's `sh` in the delay slot of a `jal`. m2c's draft (7205) loses the store
through `$a3` and returns the counter instead.

The source change, and the measured result before and after (scores, the judge used): written once from the target, it was 5 at the
first compile and 0 with one operand order (`a - table`, not `table - a`); the app records 0 under the function's own profile.
The search is `static inline Slot *getFree(s16 *out)` with a plain `for` and `break`, called twice (the matched function just before it in
the ROM is the same finder, compiled out of line). From the draft, in the app's judge run in isolation, every step improves:

- both searches as calls of one inline finder that takes the index's address: 7205 -> 3295 (decomp-repair rule `m2c_table_search_inline_finder`);
- each `M2C_UNALIGNED32` word and its halfword as one record copy: 3295 -> 495 (`halfword_triple_word_and_half_copy_record`, extended);
- the copy whose store fills the `jal`'s delay slot moved back beside the run's other copies: 495 -> 70
  (`m2c_call_slot_field_copy_back_to_run`);
- the record's fields read as members: `lhu` of the addressed index then goes above the store of the call's result: 70 -> 0
  (`m2c_field_record_view`).

Failed experiments that would otherwise be repeated: with the first two steps but not the third, a greedy chain over every family
went 495 -> 335 -> 265 on loop weights, away from the source. Retyping the parameters (`s8` to `s16`), the pushed byte count
(`D[n++]`), the subtraction as a record pointer difference and the early `return -1` guards each compiled to the same bytes as the draft's spelling.

What is controlled evidence and what is one function: the four steps and their scores are measured on this one function. That a
member store lets the frame load pass it, where a cast store does not, is read from the two orders, not from the scheduler's dump.
