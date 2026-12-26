---
title: An obstacle box test and the grid marker beside it, typed from the target: whole push-out arms, a cell helper on two records, the row product set once a row (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbours of one N64 collision file (404 and 439 instructions), whose saved bests were m2c drafts at 19722 and 28003.
Both are byte-identical in the app, with no change of compiler or flags.

**404 instructions, a rotated box against a moving point**: 2430 at the first typed compile, 0 at the sixth.

- Ten pairs of floats 16 bytes apart (`swc1 0x10($sp)`, `0x18($sp)`, `0x20($sp)`, ..) are ten `V3` locals of which only x
  and z are used, declared in the order of their slots; no unused local is needed for the frame.
- `|v| - h` with two subtractions and `bc1fl; sub.s` in the slot is a one-line `static inline f32` with a return in each
  arm (as a `?:` that reads the member in both arms 2337, as the helper 637).
- The two limits `half + margin` are two locals (one shared local: `$f2`/`$f4` exchanged, 60 more).
- The four push-out arms each hold the two stores and the call that follows them. With the stores and the call once
  after the `if` 612: the pointer the call takes then has too few references for its saved register (`$s4` for `$s2`),
  and an `add.s`, a load and a jump are merged one step too far.

From the draft the library now does it alone, 19722 -> 3477 -> 2562 -> 2012 -> 1042 -> 682 -> 27 -> 0: `frame_float_vectors`,
`scaffolded_loops_plain`, `preset_result_local_constant_returns`, `nested_restored_default_and_select`,
`branch_orientation`, `m2c_goto_staged_tail_stores_call_into_arms`, `relational_operand_mirror` (the third, fourth and
sixth are decomp-repair #7297; before them the greedy chain stopped at 1337). `float_arm_merge` looks good on the way (682 -> 292) and ends
at 252: whole arms are the exact form.

**439 instructions, a box's cells marked in a byte grid**: 5510 at the first typed compile, then 1715, 140, 95, 0.

- The bounds are two records of three halfwords 8 bytes apart, `lo` and `hi`, and the nine statements that turn each into
  cell numbers are one `static inline void toCell(Cell *c)` called twice (written out 1555). The sign: in those blocks
  the grid record's members are read by name (`lui $at; lwc1 %lo(M)($at)`), and right after them the code forms a
  member's address (`lui $s1; addiu $s1`) and loads the value again. That is
  `finding/kmc272-record-member-address-inline-copy-or-written-out.md` once more, for loads.
- The grid's origin, size and cell pointer are members of one record (separate externs 2132).
- A `mult` above the inner loop's entry test is a local set once a row, `row = z * G.w;` (in the subscript 2805: the
  loop stores bytes, so GCC won't move a product of a global out).
- `if (!(f & 4) && (f & 2))` is folded into one mask test on a word (1000); an early `return` for the first keeps both `andi`.
- Two sums per cell and the running value share locals with the corner sums and the start above the loop: own locals
  for the sums 10, for the running value 95, one local each 0.

From the draft the library reaches 3700 (callee's stray arguments dropped by hand). With the halfword records and `for`
loops written by hand, `neighbour_globals_as_record`, `branch_orientation`, `nested_guard` and
`nested_for_row_product_outer_local` (decomp-repair #7321) take it to 1495; the helper on two records is on the repair
list for `repeated_block_inline`.

One case each; the figures in brackets are controlled (one aspect undone from the exact source, or the step beside it).
