---
title: IDO 5.3 -O2: a saved register saved and never used is the loop counter's widened copy, coloured before the counter and folded away (2415 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 160-instruction N64 swarm set-up function (`aero-fighters-assaul` `func_802DA744`, since named `penguinHerdInit`): two guards,
four stores, a seed from a timer, then a `u8` loop that sets up 0x90-byte records, with a `u8` retry loop inside. The best was
2415 under the project's ido-7.1; `andi $t1, $s0, 0xFF; ..; move $s0, $t1` at both loop ends named 5.3. The target saves `$s6` and
never uses it, keeps the counter in `$s7` and 0x90 in `$fp`, and loads the stored literal 2 where it is stored.

The source change, and the measured result before and after (scores, `fast_judge` under ido-5.3, then the app's trial):

| Edit, in this order | Score |
|---|---|
| typed records, `for` loops on `u8` counters, `u8 count` | 3073 |
| `0.1f` for the pool word, every field written `list->items[i].f` | 2097 |
| `item = &list->items[i]` set after the first store, for the calls and a few fields; `!count` for `count == 0` (which alone stays 185) | 981 |
| the two floats a call filled through their addresses read once into locals before they are stored and passed on | 468 |
| one unused word, so that the frame and the homes are right | 316 |
| `a = item.scale; F = 0.1f / a; F += G;` for `F = 0.1f / item.scale + G`, `a` the local one of those floats uses later | 276 |
| one constant zero store written `i * 0` | 0 |

- **How the last one was found:** uopt's own allocation listing (`passes.py CAND.c --toolchain ido-5.3`) gives every value's
  priority. The unused register had to belong to a value coloured between `list` (20.7) and `i` (8.2). `cvt(i)`, the counter
  widened to a word, is that value when something uses it: 10.3 with this store. The product folds to zero after colouring, the
  value's copies are dead, and as1 drops them, so only the save and restore of `$s6` are left.
- The place matters: the same term in a call's argument gives `cvt(i)` 6.2, after the counter, and the two registers are
  exchanged (25). In the stored 2 (`i * 0 + 2`) it is exact as well.
- The product is scaffolding: it stands for a use of the counter the original had and the code lost.

Failed experiments that would otherwise be repeated:

- `i & 0`, `i - i`, a bare `i;`: folded before colouring, no change (276). `s32 idx = i` for every subscript: the right registers are
  taken, but the loop's end then steps `$s6` (390).
- `if (i) { }`, `if (idx) { }`, `if (hit) { }`, an unset local tested: each adds a block, which lowers every loop value's priority and
  moves the other registers (855 to 2020).
- Eight spellings of `!check(..)`, five of `tries < 0xFF`: identical code. `tries != 0xFF` hoists the constant (630).
- `0.1f / a + G` commuted, cast or with the addend in a comma: the same code or worse.
- With the records as a byte pointer, `p + (i * 0x90)` adds the product first (`addu $s2, $t9, $s5`); a row subscript,
  `&((u8 (*)[0x90]) p)[i]`, adds the base first (390 -> 5).

What is controlled evidence and what is one function:

One function. The scores are measured, and the priorities are read from the listing of our own compiles. That the original had a
use of the widened counter is inferred. decomp-repair #5631 has the steps as nine rules; with the older families they take m2c's
draft (with the callees' prototypes) from 6356 to 0. The profile hint is the waiting request 1798162503-0f0f.
