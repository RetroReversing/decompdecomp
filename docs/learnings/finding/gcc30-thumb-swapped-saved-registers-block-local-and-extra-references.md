---
title: GCC 3.0 Thumb, swapped saved registers (r4/r5, r5/r6) are fixed by a block-local first value or one more reference
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: verified
date: 2026-12-26
---

Four functions of one program with only register or copy rows left, and one that seemed to need another flag. All are
exact with `gcc-3.0-gba -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`. What decided each was read from the `-da` dumps.

Values that live in more than one block are given registers in the order `floor_log2(refs) * refs / live insns`, highest
first, and each takes the lowest free one. Values that live in one block are placed before all of them. So:

- **A pointer that loses `r4` to a counter: keep its first value in a local of its own.** `p = f(); n = g(); while (n-- != 0)
  *p++ = n;` gives the counter (8 refs, 9 live) `r4` and the pointer (3, 10) `r5`. With `first = f(); n = g(); p = first;`
  before the loop, `first` lives in one block and gets `r4`, the counter conflicts with it and takes `r5`, and `p` follows
  `first` through the copy. The count must stay one local: with `t = g(); n = t - 1;` the short-lived `t` takes `r4` first
  (35 -> 35; the count merged and the pointer split, 35 -> 0). Weighting the pointer cannot win.
- **Two pointers with equal counts: one more mention of one of them.** A `switch` whose guarded case jumps into the default
  arm (`goto plain;`) mentions the arm's variables once. Written out in both places the copies are cross-jumped after
  allocation, so the code is the same, but the destination has 14 references and not 13, and is placed before the source
  (95 -> 0). `default:` stands last. Exact at `-O2` too.
- **A countdown in its own parameter.** `t = len - 1; shift = t * 4; len = t; while (len != -1)` keeps `t` apart
  (`subs r3, r1, #1; lsls r4, r3, #2; adds r1, r3, #0`); with a counter local the subtraction is done in place in `r1`
  (370 -> 0).
- **A constant that stays in a saved register (`push {r4, r5, lr}` for `push {r4, lr}`): look for a missing label.**
  CSE follows a branch around a block only when no label stands in the block. `if (x != K && (a || b)) goto fail;` has none,
  so `K` is kept for a later compare; `if (x != K) { if (a) return 0; if (b) return 0; }` leaves one, and `K` is loaded
  again (680 -> 0). `-fno-expensive-optimizations` also gave the bytes, for another reason (`switch` constants are
  then not put in registers when the RTL is made): an odd flag that matches is not evidence that the program used it.
- **A value or 0 stored to a fixed address**: `*(u16 *)A = !on ? 0 : v;`, not volatile. The address is loaded once before the
  test and the tested register is stored in the zero arm (`cmp r3, #0; bne; strh r3, [r2]`). `on ? v : 0` with the zero written as the variable: 210;
  the same ternary through `volatile`: 1160; `if`/`else`: 630.

Failed on the way: moving the second pointer's sum into a temporary before a call fixes the swap but computes the
arguments in the wrong order (20); stepping either pointer in the call's arguments, 375-725; one inner `return` and
one `break` for the nested guard, 1120-2400 unless the default leaves the same way.

Rules (decomp-repair): `thumb_walk_cursor_copied_at_its_loop`, `thumb_case_guard_goto_default_arm_copied`,
`thumb_countdown_started_in_its_dead_parameter`, `thumb_and_or_guard_exit_as_nested_returns`,
`arm_value_or_zero_fixed_store_not_ternary`.
