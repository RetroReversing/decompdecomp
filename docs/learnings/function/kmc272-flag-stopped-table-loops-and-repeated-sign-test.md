---
title: Two sign tests in a table loader are nested arms with the shared call in both
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 119-instruction N64 function that builds a list of objects from a table and attaches each to its parent, and its
108-instruction twin that takes the table and the list as arguments (saved bests 250 and 212).

Written from the target with records (`u32 count; s32 entry[];`) and three `for` loops, the first and last
`for (i = 0; !failed && i < table->count; i++)`: the flag is 0 at entry, so the target tests only the count at the top and
only the flag at the bottom. The app's judge gave 1032 for

    if (a != 0 && parent < 0) { X } else if (parent < 0) { Y } else { Z }

GCC works that conjunction out without a branch (`sltu; srl 31; and`) and hoists `a != 0` into a frame word. The target
tests each value on its own, the sign twice (`beqz $fp; nop; bgez $s0`, then `bgez $s0`): nested tests with Z in both
arms, merged later by jump.c, 1032 -> 0. The arms turned round (`parent >= 0` first) 420; the sign tested first 1931.
The twin was 0 at its first compile from the same C.

Controlled: decomp-repair `shared_guard_second_operand_nested_arms` (#6491) makes the step from the 1032 source, and the
judge gives 0.
