---
title: A literal pool with 0x0000FFFF in the middle of a short Thumb function is a halfword result the C front end did not widen (GCC 2.96, 3.0)
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 32-instruction Thumb function that returns -1 for an index out
of range and otherwise a callee's halfword. The target has `ldr r0, =0x0000FFFF; pop {r1}; bx r1`, then a pool with 0xFFFF and the global's
address, then the other arm, `bl f; b EPILOGUE`, and a second pool. There is no `lsls r0, #16; lsrs r0, #16` after the call. Ours put one pool at the end
and extended the result, whatever `s32`, `u32`, `s16` or `u16` the two functions were given (288 combinations, none below 1040, 2.96 and
3.0 alike).

The rule, read in the source of both compilers:

- `arm_reorg` puts a pool early when a load can't reach the end. A word load reaches 1020 bytes, a halfword one 64 (`pool_range` of
  `*thumb_movhi_insn`), and the epilogue counts as 44. So the constant was loaded as a halfword.
- `c-decl.c` widens a `short` or `char` return value to `int` ("Promote the value to int before returning it"), so in C it never is. In 2.96 the test
  names the integer types only: a two-byte enum, `enum { NONE = 0xFFFF } __attribute__((packed))`, passes it and keeps the
  halfword. In 3.0 the test takes a narrow enum too.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

| step from the saved best | score |
| --- | --- |
| the saved best with `-freorder-blocks` | 1475 |
| function and callee return the packed enum, `return f(..)` | 430 |
| the address in a local, the index added by a statement of its own | 35 |
| the table's address from a symbol, not a literal | 0 |

The app records its copy in the ROM's second half as matched too. decomp-repair #5739: `thumb_halfword_result_unpromoted`,
`thumb_call_address_index_added_to_symbol`.

Failed experiments that would otherwise be repeated: `unsigned int __attribute__((mode(HI)))` is the same type as `u16` and is widened (1040).

What is controlled evidence and what is one function: one function and its copy. That the game was compiled as C++, whose front end does not
widen a return value, is a hypothesis: it would explain a plain `u16` function here, but no C++ compiler of this family was run. The packed enum is what C needs, not
proof of the source. A byte load reaches only 32 bytes, so a `u8` result should show the same early pool (not seen yet).
