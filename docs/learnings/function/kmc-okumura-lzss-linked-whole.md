---
title: Okumura's published LZSS linked whole, and three typed rewrites (palette swap, world to screen, text wrapper) in KMC GCC 2.7.2
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Eight functions of one N64 racing game (91 to 263 instructions), all `-G0 -mips3 -mgp32 -mfp32 -O2`, saved bests 735 to
8771. Each was written from the target with typed records instead of tuning its m2c draft. All are byte-identical, judged
by `fast_judge.py` and then by the app.

The source change, and the measured result before and after (scores, the judge used):

- **LZSS (five functions).** A 4096-entry `lson`/`rson`/`dad` tree with `NIL` 4096 is Haruhiko Okumura's public LZSS.C.
  InsertNode (saved best 3820), DeleteNode (1820) and Decode (2090) were 0 at the first compile from the published bodies. The one change is
  where the state lives: every global of the original is a member of `slots[slot]`, written as a full subscript each time
  (no pointer to the slot), with `u16 slot` a parameter. Decode's `getc` is a macro that refills the slot's buffer and
  leaves the loop at its end. Encode was 46 at the first compile, all of it stack slots; an output cursor in a local declared
  last (`u8 *out = dst;`, then `*out++`) made it 0. The small slot allocator (735) was 0 at the first compile from a
  matched sibling's shape. Look for a matched sibling and a published source before reading such a function by hand.
- **Palette swap over packed image records (5436).** Typed: 215. `(p->h * p->w) >> 1` for `/ 2` (the target has a bare
  `sra 1` after `mflo`, no `srl 31; addu`), and one `u8 *` cursor for both the bank header and the walk (the target steps
  one saved register, `lw $s0; .. addiu $s0, $s0, 8`): 0.
- **World to screen (8771).** With `f32 M[4][4]` and the four sums in locals: 1370. The depth computed before the three
  stores through the out-pointers, and the second result kept in the scratch float: 490. Then the y and z quotients in
  locals of their own, `ny = py / pw; nz = pz / pw;`, with x divided in place: 0.
- **Word-wrapping text drawer (6192).** Typed, with a sibling's inlined glyph lookup: 780. In steps: the `break` after the
  `if` rather than in it, 600; the backward trim cursor is the finished `str` parameter, not a new local, 440;
  the buffer's address in a local, 325; the `for .. continue` loop as a `while` that steps by hand, 25. The last 25 (the width
  and the inlined lookup's saved registers exchanged) was the loop's `i++` written at the end of each arm, with
  `p++` shared after them: 0. `chain_prefix_run_into_arms` found that one. The buffer local is not needed at the
  end: the finished source with the array named directly is 0 too.

Failed experiments that would otherwise be repeated:

- Text drawer at 25: about 900 spellings of the inlined lookup's locals and comparison, and 3456 of its two loops, gave 25
  at best except `c == up` for `up == c` (15, three other rows wrong). The cause was in the caller's loop. When two
  global registers are exchanged and the priorities are nearly equal (0.932 against 0.923), change the reference
  counts or lengths in the longer-lived one's loop first.
- World to screen: only y's quotient in its own local 1405; the quotients put in the dead `y`/`x` parameters 205 to 215.
- Text drawer: `&buf[i]` spellings, dropped prototypes and a `u16` width did not help; a local copy of the character is
  worse (130).

What is controlled evidence and what is one function:

Each shape is one function's evidence. For four of them the finished source with only that shape undone was judged, and
the new library rule takes it back to 0: `member_product_half_as_shift` (200), `header_record_and_walk_one_cursor` (15),
`walk_cursor_in_finished_parameter` (175), `projected_pair_quotients_own_locals` (1090). Families the library already
had reach 0 from the other late states: Encode's 46 (`entry_parameter_copy`, `entry_copy_declared_last`) and the text
drawer's 325 (`for_continue_do_while`, `join_tail_carried_values`).
