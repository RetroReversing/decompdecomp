---
title: row set-up loop with two byte-stepped cursors is a for loop over records
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 47-instruction menu set-up: two calls, then a 16-pass loop storing four words into 16-byte rows. A cursor steps
`addiu $v1, $v1, 0x10` over the rows, another `addiu $a0, $a0, 0x20` over 32-byte strings, beside a counter tested with
`slti $v0, $a1, 0x10`. The address of one global is held in `$s0` across both calls.
SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

`for (i = 0; i < 16; i++) { rows[i].text = names[i]; rows[i].count = 5; ... }` over a typed record array and
`char names[][0x20]`, with `list = &G;` set at the top and passed and stored: 0 by the app's judge (saved best 675,
m2c's goto form). Without the local 140; with `text` assigned last 250 (with the local) or 390 (without).

From the untouched m2c draft (1740): its cursors are `M2C_UNK *` (a word) stepped by byte counts, so each steps four
times too far. Retyping both to `char *` (rule `m2c_unknown_cursor_byte_type`) 1445, `pointer_walk_to_index` 410,
`counter_companion` 140, `held_symbol_pointer` 0.

Failed experiments that would otherwise be repeated:

`prove_chain.py` from the draft without the retype stops at 300; from the saved best (a fenced goto loop) the cursor
and record families emit no child.

What is controlled evidence and what is one function:

The match and the chain are one function. The stride error of the draft follows from C's pointer arithmetic.
