---
title: IDO 5.3, a float formatter from m2c's draft - a `u16` digit and count, one output offset read at entry, and a second local for the whole part that only costs a frame word (5839 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 140-instruction N64 function that writes a float with two decimals into a buffer, at an offset it takes from and gives back through a pointer.
The project's profile is ido-7.1, where the best stopped at 2430; the same best is 2423 under ido-5.3. The sign is the masked count,
`andi $t9, $v0, 0xFFFF; slt ..; move $v0, $t9`
(docs/learnings/function/ido53-list-updater-u8-counter-and-element-reread.md).

## Source change and scores (exact judge, isolated; the app recorded 0)

Written from the target with typed locals: 1355 at the first compile, then

- a local of its own for the fraction, and one `s32` for both the power of ten and the loops' counter: 273;
- the offset stepped as `o += n + sign;` at both ends, `o += 4; *out = o;`, and `o--` before the quotient: 3;
- the whole part and the value the digit loop divides down as one local: 0.

From m2c's draft, by library steps (the rules are decomp-repair #5648's):

| step | score |
|---|---|
| draft | 5839 |
| `m2c_halfword_digit_local` | 4770 |
| `m2c_guarded_masked_halfword_counter_while` | 4359 |
| `m2c_output_offset_beside_cursor_subscript` | 2562 |
| `register_name_merge` | 1233 |
| `truth_test_zero_compare_drop` | 538 |
| `early_step_do_while_for` | 183 |
| `parameter_copy_drop` | 7 |
| `unchanged_original_reads_to_working_copy` | 0 |

## What the compiler does

- `(f32) d` for a `u16 d` is an unsigned conversion: `andi; mtc1; bgez; cvt.s.w; add.s` with 4294967296.0. The ladder in m2c's draft is not source.
- `o = o + n + sign` gives `addu $t0, $v0, $s4`; `o += n + sign` gives `addu $t0, $s4, $v0`, the target's. `o += n; o += sign;` uses no temporary at all
  and exchanges `$s3` and `$s4` (181).
- `mfc1 $v1; move $s3, $v1` is not two locals: uopt splits the live range of one. Written as two, every instruction is right and the spill slot is one
  word too low (3 rows).

## Failed experiments

- `o += sign + n`, `o = sign + (o + n)`: 570.
- The parameter reused for the fraction: 704 (with every other edit in place).
- A `digit` declared in each loop's block and the fraction in a block of its own: 213.
- One `prove_chain.py --families all` run from the draft: 4615 after two steps, where its cap of 400 judged variants ended it.

## Scope

One function. The operand orders are controlled (one edit at a time on the same C).
