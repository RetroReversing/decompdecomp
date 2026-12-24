---
title: A swap pass with skipped pairs: unrotated for, inline member test, staged element copy (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 137-instruction pass that sorts an array of byte indexes by the records they name (bubble passes until nothing
swaps), else compares and records the last two. Flags: `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.
Exact app judge; typed rewrite first scored 4710, the saved draft-based best 1265.

Source changes that were needed (each score is the matched source with only that one undone):

- The inner loop is not rotated (`slt; beqz` at the top, `j` back): the test is in the body,
  `for (i = 1;; i++) { if (i >= count) break; ... continue; ... }` with no extra braces around the rest
  (braces compile to other code). A plain `for` with `continue`: 1320.
- A record field compared with a constant at four places is a `static __inline__` predicate (`xori; sltiu`,
  `sltu $v1,$zero,$v0` for the negation). Written out, the constant sits in a register: 2540.
- The two loaded index locals are `u32` (`sltu`): `s32` scores 200.
- `a->scores[n].first = table[i].value;` expands the destination address first; through a local of its own the source
  is read first (`lw` of `n` after the source address): direct form 905. One block per store and one shared local
  both score 0.
- The end pointer `&order[m->count]` is an integer sum, `(u8 *)(m->count + (s32)order)`, to get `addu $t0,$v0,$a2`
  (count first): 5.

Each is one function (not controlled experiments). The library rules are `for_loop_break_in_body`,
`loaded_index_pair_unsigned`, `staged_member_copy_between_elements` and `byte_element_address_integer_sum`; the
predicate is on the repair list (`prepend_unless_declared` cannot name the captured array).
