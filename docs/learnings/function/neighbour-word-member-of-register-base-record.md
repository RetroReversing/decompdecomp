---
title: neighbour word member of register base record
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 56-instruction N64 sound start-up function (`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`). A test
and set of one word named as its own global, where the target builds a neighbouring symbol's address and reads and
writes at an offset: `lui $v0; addiu $v1, $v0, %lo(state); lw $v0, 0x14($v1)` ... `sw $v0, 0x14($v1)`.

Writing it as a member of a record at the neighbour, `((struct { char pad[0x14]; int m; } *) &state)->m`, went from
550 to 0 on the app's judge. A pointer local to the neighbour indexed at `[5]` was also exact.

Failed: the direct global (`D_x`, or through a `__base_` pointer) folds into `%lo(D_x)` (550), and
`M2C_FIELD(state, s32 *, 0x14)` folds too (550). The existing nearby families (83 children) did not help.

Controlled: decomp-repair rule `neighbour_word_update_base_member` (#5296) turns the unfixed source into an exact one.
