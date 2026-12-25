---
title: "GCC 3.0 Thumb slot grid drawer: work-RAM calls are void long calls, the slot counter steps in the argument"
kind: function
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 140-instruction screen drawer, two passes over a grid
of 2 rows by 5 columns, each cell two calls to routines in work RAM (`ldr r4, =0x0300XXXX; bl _call_via_r4`) and one plain call.
Symptoms near the end: a call's `r0` loaded after its other arguments or after the callee's address, and the constants of
`c ? A : B` in each other's registers (`r1`/`r2`).

The source change, and the measured result before and after (scores, the isolated judge):

- Typed C, callees `extern s32 D_0300XXXX() __attribute__((long_call));`: 290. The same two declared `void`: 20. A prototype
  with the arguments' types is the same as `()`; a cast of the literal address to a function pointer is 5250.
- The row test the other way round, `y = row == 0 ? 0x2F : 0x58;`: 270 alone, 0 with the `void` callees. An `if`/`else` in that
  order is the same.
- The counter's step is in the call, `f(.., slot++);`. As a statement after the call: 1755. `y = 0x2F; if (row) y = 0x58;`: 1265.
- From m2c's draft: 4887, then decomp-repair's `thumb_scaled_halfword_index_member_arrays` and
  `thumb_work_ram_thunk_call_long_call` 1168, `m2c_unknown_return_callees_void` (now for arm too) 628,
  `thumb_counter_copy_argument_postinc` (new) 133, then `discarded_result_void`, `copy_back_set`, `branch_orientation`,
  `disjoint_local_merge` and `loop_body_declaration_copies` to 0 (decomp-repair #5926).

Failed experiments that would otherwise be repeated: the global read as a symbol or as `*(T **)0x0300XXXX`, `for` or `goto`
loops, and the column's product in a local or written out make no difference here.

What is controlled evidence and what is one function: the callees' return type and the test's orientation were varied alone, on this
function. gba-gcc-296-ram-function-is-a-long-call.md has a work-RAM callee that must return `s32`: the return type belongs to
the callee, so try both. No match is recorded in the app yet: the exact C is of the copy whose extent is right, and the second copy's
extent holds the next function too.
