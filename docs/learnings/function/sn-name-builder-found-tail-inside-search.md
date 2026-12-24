---
title: a name builder keeps its found case inside the search loop, the switch default being the not-found return
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 270-instruction N64 function building a name in a global buffer: a search of a 14-entry string table, then a
14-case switch on the index. SN GCC 2.8.1 with the flags above, a per-function profile.

The source change, and the measured result before and after (scores, the judge used):

From a recorded closer attempt, 4185, to 0 with the app's judge:

- `if (!(i < 14)) return x;` after the loop is the switch's own range check: the found case's `strcpy` and cursor step
  go inside the loop before its `break`, and the return becomes the switch's `default:`.
- The call in the loop takes one argument; the draft passed the caller's own parameters around it.
- A conditional fifth argument is worked out in a local before the call (the test comes before the register arguments).
- `e = T[k]; v = K; if (e != NULL) { v = e->f; v += K; }` is one conditional that reads `T[k]` in both places.
- Field reads after a byte store go through the table again, not through the pointer local.
- The first case's arithmetic has a local of its own, not the one later used as a call argument.

The first five are decomp-repair rules (`search_found_tail_into_break`, `leaked_parameters_around_table_argument`,
`conditional_stack_argument_local`, `null_guarded_field_default_ternary`, `record_pointer_reads_from_table`); the last
is `arm_private_rename`. The chain was 4185, 4145, 2700, 1335, 600, 25, 0.

A rewrite from scratch with a typed record array was at 4240 on its first compile, 2880 with a plain `for` loop and
the test after it, and exact after the edits above.

Failed experiments that would otherwise be repeated:

A `goto` search loop (4100) and a `for` loop with the copy inside but no `default:` return (3735) are not the shape.

What is controlled evidence and what is one function:

One function. The score of each rule's child was measured with the app's judge.
