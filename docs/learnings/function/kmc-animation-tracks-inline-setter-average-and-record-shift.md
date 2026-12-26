---
title: Four functions of one animation-track file, written from the track record (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An actor holds three 32-byte animation tracks. Each function was m2c's draft with byte offsets; each was exact within a few compiles
once written from the record. No inline assembly, volatile or scaffolding.

- **Starter, 160 instructions, 2260 -> 0.** One `static inline` initialiser for the three tracks. The one member set from a global
  (`t->rate = gRate + 1.0f`, a `u8` global) is stored *first*: written last, the run's `sb` stores climb above the `lbu` (a byte access
  conflicts with every load), 1785 against 545. The outer index is `s32` and the inline's parameter `u16` (545 -> 0): with both `u16` the
  parameter copies at the entry are scheduled later.
- **Set-up, 96 instructions, 2851 -> 0.** The loop's body is the matched function just before it in the file, inlined, with a `u16`
  parameter (`addu $t3, $t1, $zero`, masked at each use). `addu $a1, $s0, $zero` ahead of the loop is a bound written `count - 1` in the
  test and in the calls before it, `count` being the call's result; one local set to `count() - 1` gives 630. The table is subscripted
  through its global, not through the local that held the allocation.
- **Mover, 134 instructions, 6734 -> 0.** Three halfword stack locals are one record: a store through a pointer can then reach them, so
  they are reloaded (`lhu 0x22($sp)`) after each. That alone is 6734 -> 1254; a `u16` counted `for` 619; a limit read twice as a member 0.
- **Shifter, 189 instructions, 6075 -> 0 at the first compile.** `t[0] = t[1]` (`lw` four times, `sw` four times, twice over), and one
  inline lookup used four times.

From the saved drafts the shipped families stopped at 805, 1545 and 4700 in 1300, 800 and 400 judged children. With the rules of
decomp-repair #6714, #6742 and #6754 they reach 0. The mover needed none: `stack_value_run_array`, `u16_counter_loop`, `store_run_order`.
