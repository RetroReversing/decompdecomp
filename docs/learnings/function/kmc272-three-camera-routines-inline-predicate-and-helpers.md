---
title: Three neighbouring camera routines typed from the target: inline helpers, a shared radius, a repeated predicate (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 camera updaters of one file (447, 446 and 561 instructions), whose saved bests were m2c drafts at 9384, 13697
and 11250. All three are byte-identical in the app, with no change of compiler or flags. One record holds every camera
global (0x800BAB0C on), and `finding/kmc272-record-member-address-inline-copy-or-written-out.md` says how its blocks
were split.

**447 instructions**: 7328 at the first typed compile, 6500 with the two rotated floats as `f32 v[2]`, 640 with the eye's
move as a `static inline`, 0 with the addresses before the constants in the other helper's parameters.

**446 instructions**: 11962 with every block a helper, 0 with the turn and swing blocks written out. The rest that
mattered: the walk loops are `do { i++; .. } while (f(..) && i < 36);` (gotos 4408), a pad halfword is `s16` (`u16` 400),
and the two stick tests are `ABS(v) < K` (m2c's `goto` arms 520).

**561 instructions**: 712 at the first typed compile, 0 at the second.

- The frame and one missing `sdc1 $f26` were `90.0f`, used by four products across two pairs of calls and loaded in the
  target between the first pair: a local, `s = sin(..); r = 90.0f; c = cos(..);`, holds it in a saved register over the
  later calls. As a literal GCC loads it after each pair.
- Three calls tried in turn, four times, is one `static inline u8` predicate: `if (f(a) || f(b) || f(c)) return 1;
  return 0;`. m2c's ladder 6625, `r = f(..) || ..` 6605, the `||` in the test 6125.
- The two floats rotated by address are 8 bytes apart: the ends of a three-float vector (two scalars 3571).
- `if (word >= 0) x = (f32) d; else x = (f32) (d + 4294967296.0);` is a `u32` member read as a float.

**From the drafts, with the library.** The 447-instruction one goes 8384 (a stray third call argument dropped by hand)
-> 4230 -> 3450 -> 2565 -> 1890 -> 1450 -> 1375 -> 0 with the inline-helper rules of decomp-repair #7202 and #7209. The
561-instruction one goes 11250 -> 5303 -> .. -> 1345 -> 1225 -> 1215 -> 0 with #7224 and #7244; its globals need no
record, because one value stored to three places as a chain (`probe.x = look.x = lookTo.x = e;`) already forms the
address the target forms.

The 446-instruction one goes 13697 -> 13177 (the two absolute values) -> 12412 (`M2C_FIELD(&D_x, u16 *, 2)` as its own
symbol) -> 10597 (`extern M2C_UNK D_x;` as the `s16` its uses read) with #7209, #7254 and #7259, then `typed_draft` 3515,
`float_argument_bits` 2585, `call_no_argument_registers_set` 1835 and `ido_global_compare_local_assign`. One step is left
that the library can't say: a `u16` and three byte globals after it are one record, because the target holds the `u16`'s
address in `$s1` and reads it twice. With that record written by hand the draft is 0; with a record of only three of the
four it is 1010, worse than none (505). `compound_update_two_step_local` looks good on the way (1835 -> 1135) and costs 130
at the end: the draft's own `t = G + 1; G = t; if ((s16) t >= 11)` is exact.
