---
title: A menu's entries appended through one counter, an || kept in a flag, uncast symbol arms (SN GCC 2.8.1, 5450 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:
A 208-instruction N64 function that fills a table of 0x10-byte menu entries, one of four arms for the first entry and a
common last one, and returns the count. The saved best wrote the first entry at a constant subscript and set the count
to 1 (`T[0].f4 = ..; n = 1;`), where the target scales the counter in three of the four arms (`sll $v1, $s0, 4; addu
$a0, $v1, $v0`) and steps it (`addiu $s0, $s0, 1`).

The source change, and the measured result before and after (scores, the judge used):
Written from a matched sibling (another menu builder with the same calls) it was 0 at the first compile. Taken apart
against the saved best with `fast_judge.py` (the app's judge agrees on the final 0):

- `T[n].x = ..; .. n++;` in every arm, the step after the arm's last store: 5450 -> 4380.
- `failed = 0; if (A || B) { failed = 1; } if (failed) {`: the target has `move $s1, $s0; bnez; ..; bnez; nop; addiu $s1,
  $zero, 1; beqz $s1`. 4925 alone, 1750 -> 0 as the last edit.
- `(p == G) ? A : B` for `(p != G) ? B : A` in the four arms: 4150 alone.
- no `(void *)` casts on the two array symbols: 4695 alone, 1640 -> 110. With the casts the element's address reuses the
  scaled index's register (`addu $v1, $v1, $v0`) and the stores after it share it; without them it has its own.
- the pak header reader called with two arguments, as in the matched sibling, not a leading third one: 110 -> 0.

Failed experiments that would otherwise be repeated:
Declaring the table as an array of records in place of the cast on a byte array, reading the just-stored global back,
and passing the counter for the literal 0 change nothing here.

What is controlled evidence and what is one function: one function. decomp-repair's `first_element_arms_append_counter`,
`or_condition_flag_materialize`, `ternary_symbol_arms_uncast` and `ternary_orientation_flip` (now also with casts), then
`call_arity_from_registers`, take the old best to 0 (4380, 2790, 1260, 540, 110, 0; decomp-repair #5606).
