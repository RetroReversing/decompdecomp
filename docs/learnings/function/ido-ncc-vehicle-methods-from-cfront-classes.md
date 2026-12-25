---
title: IDO ncc: vehicle and mission methods become exact with one-element sub-object arrays, inline member calls and vectors by value
kind: function
compiler: ido-5.3-ncc, ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

Three methods of an N64 flight game (`aero-fighters-assaul`), each exact as C++ and not as C. Local judge scores.

`func_8030758C` (7664 to 0) and `func_8029B2F0` (8288 to 0), recorded under `ido-5.3-ncc`:
- The sub-object with the vtable pointer declared as `Body body[1]`, so `body->method()` is a real virtual call (`lh` of
  the this-adjustment, `lw` of the function, `jalr`) and not a direct one.
- A 12-byte vector passed by value. A ternary and a chained assignment each cost a frame word, so they are written out;
  the declaration order of the locals fixed the last stack rows (4 to 0).

`func_802D8BC8` (361 instructions, saved best 80 as C under `ido-7.1`; 0 in the local judge under both ncc profiles):
- `p->stage->fade.setRemaining(t - now)`, an inline member call, keeps the sub-object address `addiu $v1, $v0, 0x6d0`
  that a plain member store folds into `0x840($v0)`.
- Arguments of the nested calls in named locals (`self`, `player`, `delta`), which also gives the target's stack slots.
- The virtual call as `p->boss->getMtx(m)` loads the vtable into `$v0` or `$v1`, the target into `$a2`. Every spelling
  tried of the real call stayed at 25 or more. The vtable read into the already spilled `s32 self` gives `$a2`: 375 to 5.
  The adjusted object as `((Mission *) (delta + (s32) p))->boss` gives `addu $a0, $t4, $s0` instead of the reverse
  operand order: 5 to 0. This spelling is a fit to the register, not evidence of the original source.
