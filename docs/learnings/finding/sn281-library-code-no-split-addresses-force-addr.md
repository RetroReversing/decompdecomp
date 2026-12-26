---
title: SDK library code in an SN GCC 2.8.1 game is built with -mno-split-addresses and -fforce-addr together
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -mno-split-addresses -fforce-addr
evidence: verified
date: 2026-12-26
---

What the functions looked like and the exact compiler and flags:

Library routines (libultra, libaudio) in a game whose own code is `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`,
stuck between 365 and 6551 for hundreds of attempts. The tell: a scalar global's whole address is built in a register and
the access has no offset, `lui $v1, %hi(G); addiu $v1, $v1, %lo(G); sh $v0, 0($v1)`, with `lui; addiu` pairs in saved registers
before a loop, while a table is indexed through `$at` (`lui $at; addu $at, $at, $v0; lw $v0, %lo(T)($at)`).

Why:

`-mno-split-addresses` alone gives the `$at` form, but then every scalar access goes through `$at` too (`lui $at; sh $v0, %lo(G)($at)`).
`-fforce-addr` puts the address in a register first, and cse and the loop optimizer share and hoist it whole. Alone, with split
addresses, it changes little. So probe the pair, not each flag. The reading of the two flags is inferred from the output.

The source change, and the measured result (the app's judge; the C is the SDK's own shape, saved bests were not edited):

| Function | own flags | + no split | + both |
|---|---|---|---|
| libultra viMgrMain, 96 instructions | far off | far off | 0 |
| libultra osCreateViManager, 92 | 1968 | 0 | 0 |
| libultra osMotorInit (two buffers), 311 | 1440 | not tried | 0 |
| libultra _Printf, 337 | 2105 | not tried | 0 |
| libaudio alFxParamHdl, 119 | 3485 | not tried | 2275, 0 with `-ffast-math` |
| libaudio alFxNew, 293 | 5605 | not tried | 2065, 0 with `-ffast-math` |

`-ffast-math` belongs to the audio files that divide by a constant: the target multiplies (`x / 1000` as `x * 0.001f`).

Failed experiments that would otherwise be repeated:

- Right SDK C is worse than a tuned saved best under the wrong flags (3182 against 420), so a flag probe of the *saved best*
  misses the pair: judge the SDK's C under it.
- An unrelated trap met on _Printf: a prototype in the candidate that conflicts with the project header's compiled, but the
  loops lost their branch-likely fills (`blezl`, `beql`): 3075, and 175 once the header's own prototype was used.
- A 64-bit quotient and remainder pair through `__divdi3` and `__moddi3` must be written `a / b` and `a % b`: calls to
  the helpers' addresses schedule differently (120 -> 0).

What is controlled evidence and what is not:

Six functions of one game are exact under the pair. For osCreateViManager the pair and `-mno-split-addresses` alone both give 0, so it
does not tell them apart. That other games' SDK copies were built this way is not checked.
