---
title: A pointer's stack slot loaded twice, the second time in the call's delay slot, is a test of the call that filled it
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 21-instruction N64 reader: open a file into `data`, read its first byte, free it. The target has

```
lw   $v0, 0x28($sp)
lbu  $s0, 0($v0)
jal  free
 lw  $a0, 0x28($sp)
```

and plain C loads the slot once into `$a0` (170). cse shares the load in a straight line, so something stood between the
two reads that left no instruction. Source: `if (open(name, &data, &size)) { ret = *data; } else { ret = *data; } free(data);`,
170 -> 0. The two arms join at a label, where cse forgets the loaded slot; they are merged after scheduling and the test of the
call's result goes with them, which also explains why the second load was not moved up into the first load's delay.

What does not do it (all 170): a struct member, an inline reader or releaser, `do { } while (0)`, a loop that runs
once, a switch on the byte, a dead flag set from the byte, an unread test of the byte. A `volatile` pointer reaches 120, and
volatile on the byte as well reaches 0: a stack local is not a hardware register, so that is not the answer, only a hint
that an ordering is missing.

decomp-repair rule `call_result_test_around_shared_slot_read`. One function; that the original tested the result is the
simplest reading, not proven.
