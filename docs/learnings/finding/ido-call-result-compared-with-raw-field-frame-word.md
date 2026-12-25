---
title: "IDO -O2: a call's result compared with a field read by raw offset costs a frame word; a record member, or the field written first, does not"
kind: finding
compiler: ido-7.1 / ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- A 385-instruction N64 radar blip drawer (`ido-7.1`, exact under `ido-5.3` with the same flags too; the `-ncc`
  front ends stay at 12). With every instruction right, the draft kept a stack frame 8 bytes larger than the target:
  81 rows, all of them stack offsets (`addiu $sp`, homes and spills), even with every m2c temporary written in place
  and the locals in the target's order.
- The tell: `if (f(p->a, 1) == *(s32 *)((s8 *)p + 4))`, the call's result compared with a field read by offset.
  The target loads the field after the call and compares it with `$v0` as it stands (`jal`, `lw`, `lw`, `bne $v0`).

The source change, and the measured result before and after (scores, the judge used), app's exact judge
(`fast_judge.py`), one edit at a time on the otherwise finished draft:

- `(*(s32 *)((s8 *)p + 4))` on the right of the call: 81. The same as `((s32 *)p)[1]`, `*((s32 *)p + 1)`,
  `(*(s32 *)((char *)p + 4))` or `M2C_FIELD(p, s32 *, 4)`: 81 each.
- A record's member, `((struct { s32 a; s32 b; } *)p)->b`, on the right of the call: **0**.
- The raw read on the left, `*(s32 *)((s8 *)p + 4) == f(p->a, 1)`: **0**.
- The other way: the finished typed source goes 0 -> 81 when that one member read becomes the raw read. The other
  members written raw (a flags word, a byte flag, a record pointer), none compared with a call's result: still 0.
- In the library as `ido_call_result_equals_field_field_first` (RetroReversing/decomp-repair#5823).

The same function's other steps, each a library rule (m2c's draft, float constants written as literals first):

- A 4x4 matrix whose translation row is read only after the calls that fill it: `f32 m[16]`, `m[12]`, `m[13]`
  (`m2c_unset_words_inside_float_matrix`, 14925 -> 4842).
- A flag preset some statements above its `if` written as the two arms of the `if` (`preset_flag_statements_between_else_arm`,
  4842 -> 3156). The target's tell is `b L` to the very next instruction with the arm's `addiu $v0, $zero, 1` in its slot.
- `v = (f(..) - *p) + 1.5707963f` stepped at the constant, `v = f(..) - *p; v += 1.5707963f;`
  (`float_sum_stepped_in_place`, 393 -> 26).
- `* 2 / 76.0f` with the integer 2 in place of 2.0f (`ido_float_mul_two_int`, 3156 -> 2036).

Failed experiments that would otherwise be repeated:

- On the 81-row draft none of these moved a row: dropping the `(f32)` or `(s32)` casts of the call arguments, `if (v)`
  for `if (v != 0)`, `x > K` for `K < x`, the callees' return types, how the record's pointer is cast.
- Writing 1.5707964f for the constant 0x3FC90FDA: it is another float; the literal is 1.5707963f.

What is controlled evidence and what is one function:

- Controlled on one function, both ways (the edit alone takes 81 to 0, and undoing it alone takes 0 to 81). Why the
  raw sum gets a word and the member doesn't was not traced in the compiler's intermediate files (hypothesis: the
  front end makes the address sum a value of its own, evaluated around the call).
