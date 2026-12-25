---
title: IDO 5.3 -O2 boss initialiser, strength-reduced cursors are one shared counter over rows, and the counter sits in the frame's spare word
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 327-instruction N64 boss initialiser, recorded under
`ido-7.1 -O2` with a best of 5147 (m2c's own draft). It copies three tables to the stack through `$at` (`lw $at; sw $at`), which
names IDO 5.3, calls virtual methods, and runs two loops (three parts, five weapon mounts) whose counter the compiler removed:
the first ends on `sltu $at, $s0, $s4` against the next frame array's address, the second on a byte offset, `!= 0x7E4`.

The source change, and the measured result before and after (scores, the judge used), all with `fast_judge.py` under ido-5.3:

- Written typed from a matched sibling initialiser (one record for the object, `B->part[i]`, one local for every vtable): 825 at
  the first compile. The only rows left were each loop's last store, which the target has before the pointer steps and `for (..; i++)`
  has after them, in the branch's slot. `while (i < 3) { ..; i++; }` (or `do`/`while`): 0. as1 breaks ties by source line, and a `for`
  header's step carries the header's line.
- From m2c's draft, by library steps alone, 5594 -> 4168 -> 3305 -> 2192 -> 1317 -> 792 -> 360 -> 100 -> 10 -> 0. decomp-repair #5659 has
  the six rules that were missing: `m2c_ido_cursor_loop_frame_bound_indexed`, `m2c_ido_cursor_loop_offset_bound_indexed`,
  `m2c_sequential_do_while_counters_one_local`, `m2c_vcall_shared_float_word_arguments`, `m2c_shared_zero_last_argument_float`,
  `m2c_address_only_frame_slots_counter_between`.
- A cursor's base must be a row, `((T (*)[3]) base)[i]`: 2948 -> 1317 for the first loop, both loops 449.
- Both loops must share one counter: 449 -> 10. With two, uopt ends the first loop with `bne $s1, $s4` and exchanges the cursors' registers.
- The frame: the 16-word matrix, then the counter, then the three-word table. The slot of that table is four words, and the
  spare one is the counter's home (10 -> 0, together with the call results read back from their members).

Failed experiments that would otherwise be repeated:

- `(base + i * 3)` for the cursors: IDO keeps a counter stepped by 3 and adds it to the base in the loop (2935 for both loops, no gain on 2948).
- Counting the first loop by address, `(u32) &row[i] < (u32) &next`: 2199, against 1317 with the count.
- The body's `}` on the last statement's line in the `for` form: still 825.
- Array sizes right but the counter declared last, or the hole as an unused pad with the counter below: 10.

What is controlled evidence and what is one function: each step was judged alone and in the chain on this function only. The float
evidence is the target's own: `mtc1 $at, $f0; mfc1 $a1, $f0; mfc1 $a2, $f0` for a constant passed twice and `mtc1 $zero, $f20; ..
mfc1 $a2, $f20` for a shared `0.0f`; an integer constant never goes through a float register.
