---
title: SN GCC 2.8.1: unsigned `n-- > 0`, two empty low cases, and `$at` data loads
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas
evidence: verified
date: 2026-12-29
---

Three South Park: Chef's Luv Shack functions, app judge. Each row is one function, not a controlled sweep.

- An unsigned `while (n--)` or `while (n-- != 0)` in an inline memory fill compiles to a compare with -1;
  `while (n-- > 0)` keeps `addu $v0, $v1, $zero; bnez $v0; addiu $v1, -1` (1725 -> 0).
- `size = *p++;` at the top of a loop body against `size = *p;` with `p++;` at its end: 120 -> 0.
- `(char *)&header - (char *)(&header - 1)` folds to a constant; `char *base = (char *)(&header - 1);` in an outer
  statement block, then `(char *)&header - base`, emits the target's `addiu $v1, $sp, 6; addiu $v0, $sp, 0x18; subu`.
- A switch on 0x109, 0x10C, 0x10E, 0x111 whose target tests 0x109 first had two cases below that go where the default
  goes: `case 1: break; case 2: break;` (760 -> 0; one of them alone is much worse).
- A target that loads data words with `lui $at` (the assembler's macro) where ours uses `lui $v0` was built with
  `-mno-split-addresses` (3125 -> 2650, needed for the exact match).

Failed: `-fno-strength-reduce` for the fill loops (7180); loop spellings `for (i = n; i--;)` and `do {} while (n--)`
(all compare with -1).

Rules: decomp-repair #8317.
