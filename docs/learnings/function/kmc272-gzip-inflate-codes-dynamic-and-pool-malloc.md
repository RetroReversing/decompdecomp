---
title: gzip's inflate_codes and inflate_dynamic, and the pool malloc beside them, under KMC GCC 2.7.2
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Three functions of one N64 game: gzip 1.2.4's `inflate_codes` (497 instructions, saved best 36736), `inflate_dynamic`
(812, 14619) and a best-fit pool `malloc` (90, 3660). The bit macros and the game's refill are in
`kmc272-gzip-inflate-static-pool-shapes.md`.

The source change, and the measured result before and after (scores, the judge used):

Each was written new, not tuned from its machine draft; the app's judge recorded 0 for all three.

- `inflate_codes`: 0 on the first compile. The published loop, with `mask_bits` as a `u16` table and no window: a
  literal is `*out++ = (u8) t->v.n;` and the copy is `while (n) { *out = *(out - d); out++; n--; }` with `d` the plain
  distance.
- `inflate_dynamic`: 3175, then 0. The published source with these differences: the lengths array is static, the two
  incomplete-tree messages are gone, and `huft_free` is a `static inline` expanded at every call. The one wrong shape was
  the three repeat loops: `while (j--)` on the unsigned `j` compares the stepped value with -1, where the target copies
  the old count and tests the copy (`addu $v0, $s0, $zero; bnez $v0; addiu $s0, $s0, -1`). `while (j-- > 0)` gives that.
- Pool `malloc`: 400, then 0. The block header is the matched `free`'s: two links, then `unsigned used:8; unsigned
  size:24;`, which gives `lbu` for the flag and the `and` with 0xFFFFFF for the size. The last 400 was the order of an
  `if`'s arms: with the longer arm (the next block is free) first, the one-store arm moves into a `bnel` delay slot.

Failed experiments that would otherwise be repeated:

- In `inflate_dynamic`, giving each repeat loop a signed count of its own (family `loop_reread_split`) goes 3175, 2880,
  1925, 975 and stops there.
- Earlier attempts on the `malloc` with byte offsets off a `char *` scored worse than the draft (4050 and 4304).

What is controlled evidence and what is one function:

From the 3175 source, decomp-repair's `postdec_guard_above_zero`, extended with the loop form, gives one child, judged 0.
From the 400 source, the existing family `branch_polarity` reaches 0 in one step. The rest is one function each.
