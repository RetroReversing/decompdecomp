---
title: IDO -O2 variadic property setter whose m2c draft splits the cursor into a local a step and its switch into a goto ladder
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- `aero-fighters-assaul/func_80228950` (227 instructions, the light pool's property setter; the app renamed it `setLightProps` after the match).
- Four argument homes stored, `addiu $s0, $sp, 0x4C` in a branch slot, a loop that rounds `$s0` and loads the tag, `beqz` to the epilogue, then
  `beq` against 1, 2 and 3 and a `b` to the default. Tag 1 reads a word, tags 2 and 3 three doubles each (`andi 1` / `andi 2` / `~7` trees read by
  `ldc1 -8($v0)`).
- m2c's draft (17516): fixed parameters, `var_s0 = &arg1` inside the guard's condition, `var_s0_2` .. `var_s0_5` and `temp_s0` for the one cursor, the
  tags as `if (v != 0) { if (v != 1) { if (v != 2) { if (v != 3) {default} else ..`, closed by `goto loop_4;`. The saved best, tuned from it, was 2632.

The source change, and the measured result before and after (scores, the judge used):

- Written from its matched neighbours (`(s32 lightId, ...)`, the comma form of `va_arg` for words, the IRIX three-way macro for doubles, `while (1)`,
  `switch` with `case 0: return;`, a typed 0x20-byte record): 0 at the first compile (fast_judge, then the app). The same C is exact under
  `ido-5.3 -O2` too, so the function says nothing about which of the two built it; its profile was left alone.
- From the untouched draft by the library (decomp-repair #5743's two rules, then a shipped family):

| step | score |
|---|---|
| m2c's draft | 17516 |
| `m2c_variadic_split_cursor_va_arg` | 9060 |
| `m2c_tag_loop_ne_ladder_default_switch` | 120 |
| `field_pointer_local_read_again` | 0 |

- A cursor that m2c sets inside the guard's condition is only a filled branch slot. Set before the record's address it is scheduled above the guard's
  branch (240); set after it, it goes into the slot (120).

Failed experiments that would otherwise be repeated:

- `ido_m2c_variadic_property_switch` makes no child here (it wants one cursor and a table switch); `va_arg_cursor_unify` neither. Before the new rules
  the best of 19 picked families was `variadic_prototype` alone, 16900.
- The first rule refuses a draft that reads a tag as a halfword of its word (`M2C_FIELD(temp_s0, s16 *, 2)`): converting the rest and leaving that
  step alone gives a program that reads the wrong arguments, even though it scored lower (2987 -> 2130).

What is controlled evidence and what is one function:

- One function for the 0. The first rule also brings five other drafts of the game closer (36022 -> 20509, 16504 -> 6415, 16394 -> 7617,
  5331 -> 3348, 4831 -> 1616), judged one by one.
