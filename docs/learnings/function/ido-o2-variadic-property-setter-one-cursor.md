---
title: IDO -O2 variadic property setter whose m2c draft keeps one cursor, and one float local for both double cases
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- `aero-fighters-assaul/func_8021CEF8` (204 instructions, the setter beside `uvEnvProps`): four argument homes stored, `addiu $s0, $sp, 0x54`, a loop
  that rounds `$s0` and loads the tag, `sltiu $at, $a1, 6; jr`, two cases with `andi 1` / `andi 2` / `~7` trees read by `ldc1 -8($v0)`, three cases of
  four word arguments each stored as a byte.
- 52 attempts and a saved best of 2386 (2036 under IDO 5.3), all tuned from m2c's fixed-parameter draft.
- The trees are the IRIX header's `va_arg(ap, double)`: `& 1` is `+ 7, - 0x16`; `& 2` is `+ 0xA, - 0x28`; else `((+ 7) & ~7) + 8`; then `[-1]`.
- The table's entry 0 is the epilogue, so the source has `case 0: return;`; m2c prints no label for it.

The source change, and the measured result before and after (scores, the judge used):

- Written from its matched neighbour `uvEnvProps` (`(s32 envIndex, ...)`, the comma form of `va_arg` for words, `while (1)`, `switch`), with the three-way
  macro for the doubles: 0 at the first compile (fast_judge, then the app).
- From m2c's untouched draft by the library: 4831 -> 245 with the decomp-repair rule `ido_m2c_variadic_property_switch`, -> 0 with `float_local_merge`.
- The 245 is one declaration: with an `f32` local for each double case the second lives in `$f12`, the argument register of the only call it reaches;
  one local for both cases keeps it in `$f20`, as in the target.

Failed experiments that would otherwise be repeated:

- `va_arg_cursor_unify` proposes nothing on this draft: it wants the step after the tag in a temporary of its own.
- The closer score under IDO 5.3 was no evidence of the compiler: the exact source is under the function's own IDO 7.1 profile.

What is controlled evidence and what is one function:

- One function. The rule's child, with and without the merged local, is the controlled part (245 against 0).
