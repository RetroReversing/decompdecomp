---
title: A local record's word read off the stack pointer, its byte through a saved register (GCC 2.96)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -freorder-blocks -fschedule-insns2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 42-instruction Thumb search,
`for (i = 0; i < p->num; i++) { if (f(i, &e) != 0 && (e.flags & m) == m && e.id == k) return i; }`. The target keeps `&e` in a
saved register for the call and the byte (`mov r6, sp; ... ldrb r3, [r6, #27]`) and reads the word off the stack pointer
(`ldr r3, [sp]`). Ours read `ldr r3, [r4]`, and `i`, `m` and `&e` had r5, r6 and r4 for the target's r4, r5 and r6.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded the function and
its copy at another address as matched):

| step | score |
| --- | --- |
| the plain `for`, `-O2` | 1215 |
| the same, `-O1 -freorder-blocks -fgcse -fschedule-insns2`, or `-O2`'s passes at `-O1` | 65 |
| `i = 0; if (i < N) { p = &e; do { if (f(i, p) != 0 && (p->flags & m) == m && e.id == k) ..; i++; } while (i < N); }`, without `-fgcse` | 30 |
| the same with `p++; p--;` after `p = &e;` | 0 (5 with `-fgcse`) |

The rule, read in the dumps (`-da`) and the source:

- GCC 2.96 sets the word's address in a register of its own first (Thumb takes no negative offset from the virtual frame register), so cse
  puts the `&e` it already has there. Only when that address stays alone in its block does combine fold it into `[sp]`. So the pointer
  must be set outside the loop, where cse inside it does not know it, and the word read from `e`, not from the pointer. `-fgcse` shares
  the address again over the whole loop: leave it out.
- The step up and down is a lever, not the original's C: it leaves the note that halves the pointer's priority
  (gba-gcc296-frame-address-priority-of-gcc30). GCC 3.0 at `-O2` gives the target's instructions from the plain `for`.

Failed experiments that would otherwise be repeated, at 65 unless said: nested `if`s, `continue`s, `goto`s, `?:`, the record as bytes, the
pointer set in the loop; the record as words (530); an `inline` test (1520); 18 further flags, each alone. From 30: ten spellings of the flag
test, `u8` and `s32` copies of the mask, fences round the test, the pointer or the loop. `do { } while (0)` between the byte's
test and the word's also ends cse's block and gives 30 from the plain `for`.

decomp-repair rule `thumb_loop_frame_record_pointer_before_do` (#5713) goes from the 65 to 0 in one step.

Two others of the same game, matched the same day with their copies, both at 0 once profile and C were both right:

- A 54-instruction page drawer, `for (i = 1; i >= 0; i--)`: 1170 at `-O2`, 290 with `-freorder-blocks`, 230 with `-O2`'s passes at `-O1`,
  then 0 with `for (i = 0; i < 2; i++)`. The rule `thumb_countdown_step_above_calls_count_up` now takes a `for` too (#5713).
- A 52-instruction number formatter: 2455 at `-O2`, 1585 with `-freorder-blocks`, 380 with `-O1 -freorder-blocks -fgcse
  -fschedule-insns2`, then 0 with the buffer indexed by name (no pointer copies of it: 15) and the parameter itself walked, not a copy
  of it. The library does both (`copy_back_set`, `parameter_copy_drop`).

What is controlled evidence and what is one function: each row changes one thing on the same source; three functions and their
copies. Try the three profiles on a saved best before editing it: which one fits differs from function to function here.
