---
title: IDO 5.3 -O2 a loop unrolled by two over 16-byte vertices is one for loop on a record array parameter, its flag read at each test
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 496-instruction N64 leaf that scales three colour bytes of each vertex by three float parameters, by their cubes where the
vertex's halfword flag is zero. The target does one pass alone for an odd count, then two a pass; most of its length is
IDO's float to unsigned byte conversion, nine times. It was recorded under `ido-7.1` and stood at 14795 after 53 attempts, on an
edited m2c draft.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app: 0 under `ido-5.3` (applied for this function only); the same source is 21505 under `ido-7.1`.

```c
for (i = 0; i < n; i++) {
    p = &vtx[i];                    /* vtx a parameter of the record type */
    c = p->r;
    if (p->flag) { t = r * c; } else { t = r * r * r * c; }
    p->r = t;                       /* the same for g and b */
}
```

Each alternative alone, from that source, under 5.3:

- `vtx` a `u8 *` parameter: `p = (Vtx *) (vtx + i * 0x10)` 21505, `&((Vtx *) vtx)[i]` 10 (only the `addu` operands of the element address
  left: the target has the scaled index first).
- the fields read by offset through a `u8 *p`, with the parameter typed: still 0. It is the subscript of the typed parameter that counts.
- the flag in a `u16` local: 95.
- `vtx[i].r` written out instead of `p`: 13885. No local for the colour byte: 25855. The products stored from each arm (no `t`): 81085.

Hints that it was 5.3: 7.1 stayed at 5590 for the best of 48 spellings, where 5.3 gave seven under 600.

From m2c's untouched draft, `prove_chain.py` in two stages: 32590 -> 19960 (`m2c_unrolled_pair_odd_pass_for`, new in decomp-repair
#5912) -> 5050 (`m2c_unsigned_to_float_ladder_fold`), then 865 (`field_pointer_local_read_again`) -> 265 -> 0 (`float_local_merge`
twice). With `single_use_inline` in one greedy run it stalls at 4960, and with the reread before the loop at 13160.

What didn't work: a first typed loop judged only under `ido-7.1` (13475 with one float local for the byte and the product): a
better 7.1 score of other C, not a step towards this one.
