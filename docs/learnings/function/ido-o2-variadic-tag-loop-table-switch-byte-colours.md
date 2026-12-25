---
title: IDO -O2 variadic property setter with a table switch in its tag loop, whose m2c draft loses the unsigned byte conversions and case 0
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- `aero-fighters-assaul/func_8022E304` (0x8022E304, 621 instructions; a billboard's property setter: a list of tag and values ended by 0, fifteen tags
  through a jump table). Exact under the recorded `ido-7.1` and under `ido-5.3` with the same flags, so the profile was left alone.
- `cfc1; ctc1; cvt.w.s; .. andi 0x78 ..; bltz; ctc1; sb` for each colour: a float stored in a `u8`. m2c writes `(s8) (s32) (f * 255.0f)`.
- `sltiu $at, $a1, 0x10` on the tag itself, and a table whose first entry is the epilogue: `case 0: return;`, which m2c leaves out.

The source change, and the measured result before and after (scores, the judge used):

- Saved best 4739 after 67 attempts tuned from the draft. Typed C from the target was 0 at the first compile (`fast_judge.py`, then the app): the
  record's members, the header's `va_arg` choice for doubles, `while (1) { tag = va_arg(..); switch (tag) { .. default: message; case 0: return; } }`, one
  `f32 value` for the four colours, the alpha and the doubled height. Its siblings' matched C (the light and environment setters) has the same macros.
- What each edit is worth from the draft with its cursor already written back (20509):

| edits | score |
|---|---|
| colours stored as `u8` | 4154 |
| the loop and switch with `case 0: return;` | 20154 |
| the seven float locals as one | 17575 |
| `u8` stores and the loop | 3659 |
| and one float local | 1065 |
| and the stored byte tested as the member, not through its word temporary | 180 |
| and the record pointer set before the cursor | 0 |

- From the untouched draft by the library (decomp-repair #5783, two rules, with #5743's cursor rule and shipped families): 36022,
  `m2c_float_unsigned_byte_store` 12442, `m2c_variadic_split_cursor_va_arg` 4154, `m2c_tag_loop_table_switch` 3659, `independent_statement_swap` 3310,
  `float_local_merge` 3301, 900, 885, then `stored_member_readback` with `m2c_temps_written_in_place` in one combined step 0.

Failed experiments that would otherwise be repeated:

- Testing the member while the word temporary stays (`t = va_arg(..); p->b = t; if (p->b)`) compiles the same as testing `t & 0xFF` (3659 both): the
  temporary has to go.
- `x = p->f; x * x` and `p->f * p->f` compile the same here.

What is controlled evidence and what is one function:

- One function. Over the game's stored drafts the byte rule brings five of the six that compile closer and the switch rule five of six; the
  exceptions (71377 -> 83497 and 5535 -> 5810) are other functions' drafts, not looked into.
