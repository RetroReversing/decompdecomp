---
title: Score board rows, typed from the target; a ternary stack argument needs a conversion, and the loop's text buffer address a pointer set before it
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

`func_80027C44` (brunswickbowling, 537 instructions, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`, its own profile; `-mfp32` scores the same): a loop that draws four rows, each a dozen calls. Saved best 16405,
from m2c's draft. The app's judge gave every score.

**Written once from the target with records it was 4704.** The draft's `x = 0x540000; ... x >> 0x10 ... x += 0x1A0000 + 0x70000`
is loop.c's own reduction of `(s16) (y + 0xC)` for a counter stepped `y += 0x1A; y += 7;`, and its byte pointers stepped by 3
and 1 are `T[i][k]` and `order[i]`. Then, in the order they were found:

| step | score |
| --- | --- |
| typed rewrite, `while (1) { if (i >= 4) break; ... }` | 4704 |
| the text call prototyped with `s16` positions and a pointer, two bytes held in `s32` | 5508 |
| the buffer's address in a pointer set before the loop (`text = buf;`), read from its first use as a stack argument on | 1159 |
| a second extern name for the match state inside the loop | 664 |
| the counter's two steps together, then `inset += 0x16` | 140 |
| the other arm's `&names[order[i]]` read through a local `s32 a = order[i];` | 0 |

What each shows:

- **A `?:` as the 5th or later argument.** Unprototyped, GCC expands `f(.., i == 0 ? A : B)` straight into the argument's
  stack word, so each arm has its own `sw`. The target has `lui; j; addiu` / `lui; addiu` and one `sw $v0, 0x14($sp)` in the
  `jal`'s slot: any conversion of the `?:` (a pointer parameter in a prototype, or `(void *) (c ? A : B)`) makes the value in a
  register first (2858 -> 0 with everything else in place).
- **`addiu $t1, $sp, 0x30; sw $t1, 0x88($sp)` before the loop, `lw` of it at each later use.** The buffer's address is kept
  across the loop. Written as plain `buf`, the block's one address is not worth hoisting to loop.c (`savings 1 not
  desirable` in the `.loop` dump), takes a saved register and pushes the counter to the stack.
- **The second extern name is scaffolding.** cse2 makes the hoisted address of a symbol a copy of the pseudo that held it at the
  function's entry, which then lives across the calls in `$s1`; the target has it in `$a0`, dead at the first call. The
  original's form is not known. Without the second name the function is at 495.

Failed on that last point (all still 495 or worse in place): the entry test as `&&`, a ternary, inline helpers, a C++ method, a
one-case `switch`; a pointer to the state set before the loop or at its top; an array extern; a one-shot loop round the
counter's start. The money lines as an inline helper expanded twice compile to the same code as written out.

decomp-repair #5653 has the rules: `stack_argument_ternary_converted`, `arm_calls_last_stack_argument_ternary`,
`loop_buffer_address_pointer_before_loop`, `arm_only_call_byte_index_local` (6289 -> 2813 -> 4329 -> 140 -> 0 from the source
with those four undone). The draft's shifted cursors and the second name are on the repair list.
