---
title: An N64 view controller is C++ over IDO 5.3 (`ido-5.3-ncc`), exact there and nowhere else, with an inline byte pick, a default-first switch and block-scoped out floats
kind: function
compiler: ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 326-instruction N64 function that turns five button presses into a view number, then builds the view's matrix through
two virtual calls. The project's default is C, `ido-7.1` with the same flags; several of its matched functions are
`ido-7.1-ncc`.

Signs in the target, before writing anything:

- an object pointer reloaded once for two stores in a row (`lw $t7; sw $v0, 0xE8($t7); sb $zero, 0xEC($t7)`), which is
  IDO 5.3's back end: 7.1 loads it twice;
- virtual calls through `{s16 delta; s16 index; fn}` tables, and a word kept beside its own low byte with both arms
  "0" and "anything else" loading the same table entry: an inline function with a `u8` parameter.

The source change, and the measured result before and after (scores, the judge used):

By hand with `fast_judge.py`, a typed class for the object and one for the vehicle, methods declared up to the slot used:

| source | ido-5.3-ncc | ido-7.1-ncc | C, ido-5.3 | C, ido-7.1 |
|---|---|---|---|---|
| first compile | 240 | 1142 | 5512 | 6102 |
| floats declared in the block that uses them, `if (*view != 0) switch (*view) { default: .. case 5: .. case 0xB: .. }` | 0 | 895 | 5522 | not run |

The C columns use a macro with conditional expressions in place of the inline function and were not worked on further.
The app has `ido-5.3-ncc` now: `try_compiler` confirms a candidate under it and `suggest` records the match.

From m2c's untouched draft the library gets there with no step by hand, 16183 -> 0 (`prove_chain.py` in two stages, the
C++ wrap and the tested virtual call, 3890 -> 3900, applied by themselves).

Failed experiments that would otherwise be repeated:

- The three-way `if (v != 0) { if (v == 5) .. else if (v == 0xB) .. else .. }` instead of the switch: 5850, and with
  `if (v != 5 && v != 0xB)` first 5950. A `case 0: break;` in place of the `if` around the switch leaves two extra
  instructions.
- `pick(w, &first[n], &second[n])` with the two entries' addresses as arguments: 17548 where the index as the argument
  gives 7613 (the same draft). NCC computes both addresses before the test.
- m2c's word and picked entry left in locals in front of the call, instead of read in the call's arguments: 2814 with
  everything else exact.
- `else if (c) { x = A; } else { x = B; }` for an `if` in an `else` block of its own: 580 with everything else exact.
