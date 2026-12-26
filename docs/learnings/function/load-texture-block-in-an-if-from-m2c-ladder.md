---
title: gDPLoadTextureBlock inside an if from m2c's ladder, and a doubled s16 row index spelled as a shift (KMC GCC 2.7.2, 8095 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

mission-impossible func_800449A8, 199 instructions: fills four vertices of a double-buffered table, writes them back, loads a
16 bit texture when it is not the last one loaded, and draws two triangles. `div` with its `break 7` and `break 6`,
`blez` over `addiu $a1, $v0, 0x7FF` and `slti $v0, $v1, 0x800` are the SDK's CALC_DXT and MIN.

Typed C from the target: 4090, then 250, then 0 (the app's judge).

- 4090 -> 250: the load-block word written exactly as the macros expand (`MAX(1, w * 2 / 8)`, `(0x800 + MAX(..) - 1) / MAX(..)`),
  and `n = i; if (flag) { n = ..; }` instead of a conditional expression. The width must stay `w * 2 / 8`: `w / 4` scores 2545.
- 250 -> 0: the doubling of an `s16` local from an `s16` parameter. `n = i * 2` and `n *= 2` give `sll 16; srl 15`; `n = i << 1`,
  `n <<= 1`, `n += i` and `n += n` give the target's `sll $v1, $a1, 1`. `n = i * 2` is exact too when the parameter is `s32`.
  An `s32` local with the cast at the index is worse (590 to 790).
- each vertex's texture coordinates before its position. The target's `sh $zero` of the next vertex stands above the last
  coordinate of the one before; that is the scheduler (210 when copied into the C).

decomp-repair #6848 has rules for the ladder, the row index and the zero store (8095 -> 4970 from the m2c draft). The packets
need gbi_cursor_chain_packets extended (on the repair list): by hand that gives 220, and field_pointer_local_read_again 0.
