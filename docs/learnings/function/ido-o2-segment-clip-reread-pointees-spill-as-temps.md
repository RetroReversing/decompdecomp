---
title: Slots below the locals are pointees read again, not start copies: a segment clipped to a box (IDO -O2, 18779 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared (exact under ido-5.3 too)
evidence: verified
date: 2026-12-25
---

## Case

A 252-instruction N64 leaf that clips a segment to a box: six `f32 *` parameters read at entry, a `slope`/`intercept` pass in `$f20..$f26`,
then the heights moved by how far each end moved (`if (x0 != startX && dx != 0.0f) z0 += dz * ((x0 - startX) / dx);`), all six stored back.
Its matched neighbour does the same clip without the heights (62% similar code). The saved best was 6069.

## The sign

    lwc1 $ft0, 0($a3) ; swc1 $ft0, 0x30($sp) ; lwc1 $fs3, 0x30($sp)     a value stored to a slot and loaded back at once
    lwc1 $ft4, 0($a0) ; mov.s $fs0, $ft4 ; swc1 $ft4, 0x38($sp)         a value and its working copy in two registers

with those slots (0x2C to 0x38) the lowest of the frame, under eleven words that the locals fill exactly. They are uopt's own saves of
`*px0`, `*py0`, `*px1`, `*py1`: the source reads the parameters again (`x0 != *px0`, `(x0 - *px0) / dx`), which is safe since they are
stored to only at the end.

## Source changes and scores (exact judge, isolated; the app recorded 0)

- Typed source with `startX = x0` locals and `slope = dy / dx`: 9583.
- `slope = (y1 - y0) / (x1 - x0)`, with `dx` and `dy` kept for the later tests: 1400.
- `*px0` read again in place of `startX` (all four): 310, only entry order left.
- Loads in the order z0, x0, y0, x1, y1, z1, then dx, dy, dz: 110; `x0 = *px0; y0 = *py0;` on ONE source line: 20.
- The vertical arm's statements on lines of their own (`x1 = minX;` / `x0 = minX;`) instead of a whole `if`/`else` on one line: 0.

From m2c's untouched draft, `prove_chain.py` in one run: 18779 -> 12410 -> 6025 -> 1018 -> 806 -> 145 -> 55 -> 22 -> 0 with decomp-repair #5860's
`m2c_float_temp_copies_one_name`, `m2c_named_differences_quotient_written_out`, `m2c_pointee_start_slots_reread` and
`pointee_float_load_pair_line_join`, and the older `independent_statement_swap` and `ido_sp_declaration_order`.

## Failed experiments

- Over 7,000 entry spellings with `startX`..`endY` as locals (which name is loaded first, chained assignments, the pointee
  read twice at entry, every use by either name, random statement orders): none under 785. `endX = *px1; x1 = endX;` looks like the
  target's store and reload but uopt puts `endX` in place of `x1` everywhere: 6622 for that end, 17155 for both.
- `register` on any one or two of the locals: no change.
- `dz = *pz1 - *pz0` beside the reread pointees: 1535; `dx` and `dy` so too: 6105.
- ido-7.1-ncc and ido-5.3-ncc: 2978 where C gave 1400.

## Scope

One function. ido-5.3 and ido-7.1 gave the same score for every source judged under both, so it says nothing about the file's compiler.
