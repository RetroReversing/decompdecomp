---
title: IDO 5.3 -O2 terms worked out before a branching loop stay there only when a parameter they read is given a new value; a branching loop unrolls only while its body is small
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 576-instruction N64 leaf that blends three colour bytes of each 16-byte vertex towards a colour, by a factor or, where the
vertex's halfword flag is zero, by its cube. One pass alone for an odd count, then two a pass, with IDO's float to unsigned
byte conversion nine times. It was recorded under `ido-7.1` and stood at 53546 after 76 attempts, on an m2c draft. The
colour scaler of `ido53-vertex-colour-scaler-record-array-parameter-unrolled-pair.md` is its sibling.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app: 0 under `ido-5.3` (applied for this function only).

```c
rk3 = rk * rk * rk;  gk3 = ..;  bk3 = ..;       /* the three cubes first */
ro3 = (1.0f - rk3) * 255.0f * r;  ..
r = (1.0f - rk) * 255.0f * r;  ..               /* the parameter itself, not a local */
for (i = 0; i < n; i++) {
    v = &vtx[i];
    old = v->color[0];                          /* before the test */
    if (v->flag != 0) { t = rk * old + r; } else { t = rk3 * old + ro3; }
    v->color[0] = t;                            /* the same for g and b */
}
```

What each choice does, under 5.3:

- The linear terms in locals (`ro = (1.0f - rk) * 255.0f * r;`): uopt writes a local set once from values that never
  change back into its uses, so the products move into the loop's arms. Storing them in the parameter ends that, for the
  cube's terms too. The target shows it: `mul.s $fs1, $ft0, $fs1`, the parameter's own register.
- `vtx[i].` written out in place of `v`: the loop is not unrolled at all (244 instructions). The same without locals for the
  cubes (240). The unroller takes a body with branches, but only up to a size, so a draft with far too few instructions may
  just have a body that is too long.
- The byte read in each arm instead of before the test: 5675. The first pass looks the same either way, because the local is
  forwarded into both arms; only the second copy in the pair converts it before it reads the flag.
- Each cube beside its term (`rk3 = ..; ro3 = ..; gk3 = ..;`): 365. One local for the byte and the result: 20.
- The flag in a `u16` local: 2030.
- `v->color[0] = flag ? a : b` stores in each arm under the C compilers (356 instructions); `(u32) (flag ? a : b)` joins as the
  local does.

The same loop under `ido-7.1` was 6043 at best over the same spellings, and `ido-5.3-ncc` 16299 without the early read.

From m2c's untouched draft, `prove_chain.py` in stages: 71207 -> 53787 (`m2c_unrolled_pair_odd_pass_for`, widened) -> 51017
(`m2c_unsigned_to_float_ladder_fold`) -> 47142 (`m2c_float_unsigned_byte_store`); then 29632 (`field_pointer_local_read_again`)
-> 3099 (`m2c_parameter_last_product_in_place`, new) -> 387 (`ido_arms_shared_field_read_first`, new); then 143, 103, 14
(`independent_statement_swap`); then 0 (`ido_sp_frame_gaps`). The new and widened rules are decomp-repair #6038. The ladders have to be folded before the pointer's reads are
written out: in one greedy run it stops at 39079.

What is controlled evidence and what is one function:

One function, exact bytes. The alternatives were measured one at a time from sources that differ only there. That a size
limit decides the unrolling is a reading of which spellings unrolled, not of uopt itself.
