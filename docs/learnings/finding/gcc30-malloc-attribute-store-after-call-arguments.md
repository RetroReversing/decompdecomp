---
title: GCC 3.0 puts a store through an allocated pointer after the next call's arguments only when the allocator has the malloc attribute
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 102-instruction Thumb function that fills a zeroed
list from its allocator in a loop, `*out++ = p; n++; lines += g(&info, p) + 1;`. Every register was right. The target has
`movs r2, #1; mov r0, sp; adds r1, r4, #0; stm r5!, {r4}; add r8, r2; bl g`, ours had the `stm` before `mov r0, sp`.

The rule: the scheduler after reload (sched-deps.c) takes a call as reading memory at the callee's symbol. A store through a
pointer of unknown base may write there, so the call truly depends on it. It then has the priority of the call's own arguments,
and the original order puts it first. With `__attribute__((malloc))` on the allocator the result is marked REG_NOALIAS, and
alias.c (`record_set`) gives the pointer an address base of its own. A copy of it stepped by a constant keeps that base. The
store no longer conflicts with the symbol, only the memory flush at a call is left (an anti-dependence, cost 0), and the store goes
behind the arguments. So a store through an allocated pointer that stands between a call's arguments and its `bl` says that
the allocator was declared with the attribute.

The source change, and the measured result before and after (the isolated judge; the app recorded 0):

| C | score |
| --- | --- |
| typed C, `T **alloc(void *, s32, s32);` | 70 |
| the prototype with `__attribute__((malloc))` | 10 |
| and `out = list` before `n = 0`, with `lines` declared before `n` | 0 |

The last row is a tie: both counters have 6 references over 100 instructions, and global.c gives the first register to the one
declared first. Without that swap the reordered start values score 965.

Failed experiments that would otherwise be repeated: nine spellings of the store, the count and the call (the store inside the
call's argument, `n++` on either side) stay at 70 or are worse; so do all 72 orders of the start values tried without the attribute;
`list[n++] = p` needs an index register (5087).

What is controlled evidence and what is one function: a homemade pair compiled with the pinned `cc1`, the same loop over
`int *plain_alloc(int)` and `int *marked_alloc(int) __attribute__((malloc))`, differs in this one place: `stmia r5!, {r4}; mov r1, r4;
mov r0, #5; bl note` against `mov r1, r4; mov r0, #5; stmia r5!, {r4}; bl note`. The dependence was read in the `.sched2` dump.
decomp-repair #7415 has `thumb_allocator_malloc_attribute`; `priority_tie_declaration_order` makes the swap.
