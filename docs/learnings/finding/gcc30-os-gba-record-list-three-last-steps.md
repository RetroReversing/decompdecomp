---
title: GCC 3.0 -Os (Thumb): where a serial loop, an allocator and a list builder were decided
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: verified
date: 2026-12-26
---

Three GBA functions, plain typed C, `-Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`, the app's judge. Each is one
function's result, not a universal rule.

- A serial receive routine with two counted loops: the target has `adds r4, r6, #0` (the word cursor) before the
  `cmp r3, #0; beq` that picks the loop. Writing `cur = (s16 *)base;` before the `if` instead of at the head of the
  `else` arm: 380 -> 0. Rule `else_head_copy_before_if`.
- A first-fit allocator: the success path ends with `subs r3, #0xff` (the block's "used" word made from the "free"
  constant still in the register). `if (fits) { ..; return p; }` inside the `while (1)` gives it; `if (fits) { break; }`
  with the tail after the loop loads the constant from the pool: 1805 -> 0 (`loop_goto_form` then `goto_shared_tail`
  reach it).
- A list builder whose `switch` arms store two members of the next element: the target sets its address before the
  branch (`adds r5, r6, #0; adds r5, #8`). Writing the member that takes a call's result as `q->m` with `q = p + 1;`
  before the `switch`: 1250 -> 0. Rule `next_element_member_call_result_through_pointer`.
