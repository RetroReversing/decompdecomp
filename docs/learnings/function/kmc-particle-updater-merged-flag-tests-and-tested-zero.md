---
title: A 901-instruction particle updater from its siblings' record: flag tests merged into a word read, a zero argument converted from a tested register, corners through a stepped halfword cursor (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

The per-frame updater of an N64 game's debris particles: it moves each record, sends its quad, and spawns an effect where it
lands. Saved best m2c's draft at 33244. Written once from the target with the record, packet, vertex and rotation helper of the
two matched triangle drawers before it in the file: 3585 at the first compile with the frame already right, then 300, then 0. The
function's own profile unchanged.

What decided it, each figure the finished source with that one thing undone (standalone judge; the app's judge says 0 for the finished one):

- **`lw` and `andi 0x64` for a `u16` flags member whose other tests are `lhu`:** three bit tests joined by `||`, not one mask: `(p->flags & 4) ||
  (p->flags & 0x20) || (p->flags & 0x40)`, and `(p->flags & 0x80) || (p->flags & 0x200)` after it. `p->flags & 0x64` and `p->flags & 0x280`: 200 (one
  of them: 160 and 100). `fold_truthop` (fold-const.c) merges the tests and takes the merged mask's mode from
  `get_best_mode` (stor-layout.c): under `SLOW_BYTE_ACCESS` the widest up to a word that the record's alignment allows (read in the source). How the bits are split is free: `(& 4) || (& 0x60)` is 0 too.
- **`mtc1 $a3; cvt.s.w; mfc1 $a3` for a call's zero, `$a3` being the mask the branch just proved zero:** the argument is an integer local
  holding 0 (`dz = 0; f(m, dx, dy, dz);`). The literal `0.0f` or `0`: 740. `s16` and `s32` locals give the same bytes. The other arm passes a plain `0.0f`.
- **The quad's corners go through a stepped cursor:** `u16 *c = &p->x0; v->x = *c++ + neg; v->y = *c++ + neg; ..; v++; COUNT++;`. As members
  (`p->x0 + neg`): 3445, the four counter stores sink below all the vertices. Whether the vertex pointer is a copy of its own changes nothing.
- The two ground-height callees return `s32` as their own C says, into an `s16` local: 245 with `s16` prototypes. The comparison is `dy + p->y < h`:
  295 as `h > dy + p->y`.
- One local for the tick in both arms: 20; one an arm: 0.

m2c's `if (((D != 3) | (D != 4)) != 0 || D != 5)` is the plain `D != 3 || D != 4 || D != 5` (always true, same bytes).

m2c drafted the word read as the byte at the same offset (`t = (s32) M2C_FIELD(p, s8 *, 0xC4); t & 0x280`): a wrong program.

Library, asked with `prove_chain.py EDIT_UNDONE.c --near FINISHED.c`: the callee types (`matched_integer_prototype`), the comparison
(`sum_conjunct_relation_mirror_one`, twice) and the shared tick local (`walk_shape_chain`) reach 0. New rules, decomp-repair #7519:
`narrow_flags_mask_or_of_tests_word_read` (200 -> 0), `float_zero_argument_converted_from_tested_register` (740 -> 0),
`member_array_reads_in_order_stepped_cursor` (3445 -> 0, for an array member; named members are on the repair list); and #7520,
`m2c_byte_read_masked_above_its_width_word` (the draft, 33244 -> 33109).
