---
title: IDO 5.3 keeps the masked result in a temporary when the mask has its own statement
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 112-instruction N64 car setup registers a callback at a fixed base plus the low four
bits of a state field. The saved source scored 920 under the default IDO 7.1 MIPS II
profile and 10 under IDO 5.3 MIPS I. The two remaining differences were
`lw $a1, 0x10($t8)` and `andi $t9, $a1, 0xF` where the target loads through `$s0`.

Reloading the field into the existing registration local recovered `$s0`, but with the
mask still inside the argument the compiler wrote the masked value straight into `$a1`.
This shifted later temporary registers and scored 25. Writing the mask as its own
compound assignment yielded the target's `andi $t9, $s0, 0xF` and subsequent
`addiu $a1, $t9, base`:

```c
index = state->field;
index &= 0xF;
registerCallback(callback, index + base, mode);
```

The app verified the combined edit at score 0 and saved the alternate profile. The
`ido_global_load_argument_spare_local` rule generates the exact source when the prior
local is dead. This comparison covers one function with the profile and other
statements held fixed.
