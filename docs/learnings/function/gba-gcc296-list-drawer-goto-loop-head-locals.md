---
title: A two-level list drawer, exact as typed C with a goto loop and its limit and buffer in head locals (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks, with -O2's passes
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 246-instruction Thumb function that draws a scrolled list
of 0x24-byte rows, headings with the entries under them, by calls into work RAM. The saved best was m2c's draft with literal addresses,
19491 at `-O2`. The game is GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md).

The source change, and the measured result before and after (scores, the judge used): typed C from the target (a row record, the state as
an `extern` record pointer, the work-RAM functions `long_call`) with a grid over its loop shapes gave 0 under a scratch GCC 3.0 `-O2`. The
same C is 300 under 2.96 `-O2 -freorder-blocks`: the two arms that only set a constant (`open = 1`, the icon) move above their compares.
With -O2's passes at `-O1` (docs/learnings/finding/gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md) it is 0; the app recorded 0 for the
function and matched its copy at another address from the same C.

Each choice undone alone from the exact source, isolated judge, final profile:

| undone | score |
| --- | --- |
| the outer loop as `while (A && B)`, or `for (;;)` with leading breaks, for `loop: if (A && B) { ..; goto loop; }` | 11065 |
| the end of the screen written `0x9C` in each test, for a local set at the head | 5481 |
| the list buffer in a local of its own, for the row pointer's (`row = LIST; .. row = find(row, top);`) | 5465 |
| the buffer named in the call, no local | 6170 |
| the `u16` "open" member read into a `u16` local, for an `s32` one | 4465 |
| the `open == 0` arm first | 2110 |
| the state pointer as `*(Game **)0x03001C3C`, for the `extern` | 2555 |
| the limit declared before the first row's height | 30 |

How to see it in the target: the code falls into the outer test (no jump to a test at the bottom) and every path comes back to it with a branch; the
prologue sets three high registers, the buffer's address, 0x9C and 0x30, before the first call, though their first uses come after three calls.

What did not matter: the inner loops as `while` or as a guarded `do`/`while`, and `?:` or `if`/`else` for the icon.

What is controlled evidence and what is one function: one edit each on one source. decomp-repair's `loop_goto_form` already makes the first
row's step (11065 -> 0) and `narrow_widening` the `s32` local's (4465 -> 0). The limit and the buffer were missing: rules
`thumb_repeated_limit_literal_head_local` (5481 -> 0) and `thumb_buffer_argument_in_result_pointer` (6170 -> 0).
