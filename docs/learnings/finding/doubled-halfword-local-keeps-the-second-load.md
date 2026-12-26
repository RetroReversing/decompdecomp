---
title: a u16 global copied into an s16 local and doubled is loaded again by the next read, without volatile
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

An N64 video mode setter (183 instructions) doubles two `u16` globals into a viewport's scale and translate, then
reads both again for a float scale. The target has a second `lhu` of each, so the saved best (70) had put `volatile`
on the viewport and on the second reads. Neither is hardware.

What the source does is copy each global into an `s16` local and double that, `w = G; V[0] = w + w;`, with plain reads
afterwards. The likely reason is that the copy is a halfword load and the float conversion wants a zero-extended one,
so cse doesn't reuse the first (read from the scores, not from a compiler dump).

Scores from the best with its float literals inline:

| change | score |
|---|---|
| none | 70 |
| locals doubled, `volatile` off both the reads and the viewport | 10 |
| `volatile` off both, `w = G * 2` kept | 1455 (855 without two literals' charge) |
| locals doubled, `volatile` kept | 70 or 220, by the order of the stores |

The last 10 was the buffer index. `G = (G + 1) % 2` gives the remainder a register of its own; the target subtracts in
place (`subu $v1, $v1, $v0`). `n = G + 1; n -= n / 2 * 2; G = n;` is exact. Other spellings in the otherwise exact
source: `n = (G + 1) % 2; G = n;` 10, `G = (G + 1) % 2;` 265, `n = G + 1; n %= 2; G = n;` 265.

Failed: every order of the four stores with `w = G * 2` held in an `s16`, `u16` or `s32` local (240 at best, and that
with the second reads volatile).

decomp-repair #6444 has both steps as JSON rules (`volatile_halfword_reads_as_doubled_local`,
`next_index_modulo_two_stepped_local`).

The same pull request has a rule for a second function, a billboard queue (215 instructions, same compiler): a
projection's sums turned round by an earlier search. The products come first and the offset or translation last,
`((ny / w) * c->scaleY + c->offY)` and `w = (products) + M[3][3]`: 65 to 0, either half alone 5 and 60.
