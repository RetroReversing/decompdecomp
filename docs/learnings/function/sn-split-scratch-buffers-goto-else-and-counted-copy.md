---
title: A scratch array with offset aliases, a goto into an else arm and a pointer-walk copy, written plainly (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 283-instruction text overlay drawer (two string buffers, a line-splitting loop, three formatted lines) under
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The saved m2c-shaped best scored 970 by the judge.

The source changes, each judged by the same judge from the saved best:

- A `u8 sp[128]` scratch array with `#define sp18 (*(u8 *)(sp + 0x0))` and `sp58` (`+ 0x40`) aliases becomes two
  arrays `u8 sp18[0x40]; u8 sp58[0x40];` (970 -> 820 alone).
- `if (e == NULL) { if (c) { S; goto L; } } else { BODY; L: TAIL }` becomes `if (e != NULL || c) { if (e != NULL)
  { BODY } else { S; } TAIL }` (970 -> 240 alone, 90 with the first). The plain branch `S` lands after `BODY`,
  its `j` taking the format's `lui` in the delay slot, as the target has it.
- A byte copy walked by two pointers beside a counter becomes `for (; s[i] != 0; i++)` with subscripts (970 -> 1181
  alone, 0 with the other two).

One more shape from a clean rewrite of the same function (scored 120): a call written once after an `if`/`else` whose
arms each call a formatter gave the two arms the `lw $a2` ahead of the `lui $a1`; writing the following draw call in
both arms (jump2 merges them again) gave `lui; lw; addiu` and was exact. The library's `chain_prefix_run_into_arms`
does that step.

Failed experiments that would otherwise be repeated: a ternary format argument (635), string literals in place of the
symbol arrays (420), reading the global twice instead of holding it in a block local (723), and prototypes or pointer
types for the formatter (all 120).

One function; the first three edits are measured there only.
