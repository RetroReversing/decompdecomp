---
title: A plural suffix is a ternary in the call, and a stored member is passed read back (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 256-instruction N64 bowling game's turn-end
handler. Four calls format a message whose last argument is 's' or 0, three calls pass a member just copied to another
member. m2c's draft wrote the first as `v = 0; if (n >= 2) { v = 0x73; } f(.., n, v);` and the second as
`p->last = p->n; g(q, p->n, x);`. Symptoms: the target works out the buffer and format addresses before
`slti; bnez; addu $a3, $zero, $zero; addiu $a3, $zero, 0x73`, ours after it; and ours has `addu $v0, $a1, $zero; sw $v0`
where the target has `lw $a1` then `sw $a1`.

The source change, and the measured result before and after (scores, the judge used), all with the app's judge from the
saved best of 3330:

| edit | alone | together, in this order |
| --- | --- | --- |
| the choice written in the argument, `f(.., n, n < 2 ? 0 : 's')`, at all four calls | 215 | 215 |
| the argument read back from the member just stored, `p->last = p->n; g(q, p->last, x);`, at three calls | 3200 | 0 |

decomp-repair #5564: `default_override_call_argument_ternary`, `stored_member_call_argument_reread`. The rules alone go
3330 -> 0 in three steps.

A typed rewrite from the target was matched first, and showed two more things:

- its search loop as `for (i = first; i != current; i = (i + 1) % count)` was rotated (test copied to the bottom, the
  global kept in a register). `while (1) { if (i == current) { break; } .. }` keeps the test at the top with a plain
  `j` back, and `c = a == 0 && b == 0; if (c)` gives the target's `sltiu` and second `beqz` (these two with the stored
  members: 2220 -> 570).
- one parameter-like `sheet` local set at the top and again in a later arm left that arm's loads in another order; the
  arm's own block-scoped `Sheet *sheet` gave the target's (570 -> 0).

Failed experiments that would otherwise be repeated: for that last arm, a local for the text pointer (before or after
the record's), for the table entry or for the count changed nothing (570), a pointer to the table slot gave 560, and the
suffix in a local 1395. A cached copy of the current-player global was worse in earlier attempts (4440 and 7571).

What is controlled evidence and what is one function: each edit of the table was judged alone and in order on this one
function. Why the shared local moves the loads was not traced in the compiler.
