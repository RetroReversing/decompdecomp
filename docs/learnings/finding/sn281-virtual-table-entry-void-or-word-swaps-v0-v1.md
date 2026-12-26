---
title: GCC 2.8.1: the return type of a virtual table entry decides which of $v0 and $v1 the sums before the call get
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 99-instruction N64 C++ dialog opener. Four sums of members (`lw; lw; addu; addiu`)
stand before a virtual call whose result is dropped. The target has `lw $v1, 0x5C($a3); jalr $v1` and the best `lw $v0;
jalr $v0`, with $v0 and $v1 exchanged in all four sums, fifteen register rows.

The source change: the table entry's pointer returns nothing, `void (*f)()` for `s32 (*f)()`. 455 -> 0 (the app's judge),
with nothing else changed. A cast at the calls does the same: `((void (*)()) p->vt[11].f)(..)`. One table type per class
is right, since the factory's entry in the same function does return a pointer. decomp-repair:
`table_entry_unread_calls_void`.

Why (read from the allocation dumps): the sums and the callee's address are all short-lived and are coloured in one
block, so one of them taking the other register turns the rest round. A call that returns a word sets $v0 even when
nothing reads it; the pass that turns this into the callee's $v0 was not traced.

Failed experiments: 1800 combinations of the order of the four sums, a temporary for either operand of each, and a local for
the object stayed at 75 or more. The rest of the swap followed the callee's register every time.

What is controlled: the return type alone moves the score between 455 and 0. One function.
