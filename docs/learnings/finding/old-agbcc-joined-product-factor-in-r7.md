---
title: old_agbcc: a product behind an if/else with one factor in r7 was written in each arm
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

An 88-instruction GBA volume command. Both arms of an `if`/`else` load two factors, and one `muls` stands behind the
join: `ldrh r1; ldrb r7; b; ... adds r0, r1, #0; muls r0, r7; asrs r0, #8`. An unrelated constant before the `if` is
built in r7 too (`movs r7, #0x88; lsls r7, #1`), although r0 is free there. The function's profile was
`agbcc -mthumb-interwork -O2`.

The source change, and the measured result before and after (scores, the judge used):

Write the whole product in each arm, the byte factor first; jump2 merges the equal tails again:

    if (cmd->mode == 0) { vol = ((track->vol * cmd->scale) >> 8) + cmd->add; }
    else { vol = ((track->base * cmd->scale) >> 8) + cmd->add; }

| typed source | agbcc | old_agbcc |
|---|---|---|
| factors in locals, product behind the join | 150 | 150 |
| product in each arm, halfword factor first | 150 | 420 |
| product in each arm, byte factor first | 560 | 0 |

The last one is exact in the app too (a `compiler_experiments` trial, applied with `suggest`, for this function only).
The typed source itself came from a matched look-alike that uses the same global record: 275 to 150.

The greg dump shows why both rows go together: the `muls` in each arm needs a reload (`Spilling reg 7` at that insn),
and from then on r7 is one of the registers the reloads rotate through, so the constant gets it.

Failed experiments that would otherwise be repeated:

- **A tie does not say which build is right.** The saved C scored 275 under agbcc, old_agbcc and agbcc
  `-fprologue-bugfix`, so earlier probes kept agbcc. Judge each new shape under both builds.
- Under agbcc, about 48,000 random spellings of the loads, locals, types and product never put the factor in r7.
- The factor and the `0x110` constant in one local, a copy of the factor before `*=`, clamp helpers: no gain.

What is controlled evidence and what is one function:

The table is controlled: the same source but for the one edit, both compilers. One function.
decomp-repair rule: `thumb_joined_product_scaled_in_each_arm`.
