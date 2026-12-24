---
title: A result's last constant in an arm returned where it is set (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 24-instruction N64 input handler (guard on a global flag, then on a key, then a byte compare, then a store and a call),
filed under its address range's gcc-2.7.2-kmc -O2. It is exact under the project default, sn-n64-281 -G0 -mips3 -O2
-mgas -meb -mcpu=VR4300 -mhard-float -mfp64: the target's `move $a2, $a1` of the narrow character parameter is written
only by SN 2.8.1 here (kmc scored 825 at best on the same plain C, sn-n64-281 105 with an `s32` parameter, 0 with `char`).

The source change, and the measured result before and after (scores, the judge used):
Standalone judge, from the m2c draft under sn-n64-281 (925):
- the store through a symbol that lies inside another (`D_X`) written off that base (`base[0x30]`): 925 -> 615;
- the success arm's `v = 0;` before the closing braces and `return v;` written `return 0;`: 615 -> 0. The doubled
  `v = 1; v = 1;`, the `(v = 1, cond)` comma and the parameter copy can all stay.
decomp-repair `asm_member_view` does the first and rule `arm_result_tail_return` (RetroReversing/decomp-repair#5318)
the second.

Failed experiments that would otherwise be repeated:
`flag_returns` refuses the draft (the comma and the doubled assignment). Writing the result variable's default above
the outer `if` scores 775.

What is controlled evidence and what is one function:
One function.
