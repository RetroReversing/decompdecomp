---
title: a scissored sprite drawer's case constant through a local, and its rectangle words built in two locals (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 379-instruction N64 sprite drawer: a `switch` on two flag bits that sets a primitive colour, a CI8 TLUT and tile
load, then a plain or a scissored texture rectangle. The saved best was an m2c draft of raw packet stores (18866)
under the project's `-mfp64` profile; the target uses even float registers only and is exact under `-mfp32`.

The source change, and the measured result before and after (scores, the judge used):

The exact judge, isolated. A typed rewrite with SDK macros scored 4310 at its first compile. Then:
- the TLUT's load tile as size 4b, a signed switch index, and `case 0` and `case 2` as separate identical arms: 3510;
- the scissored macro's t term testing `(yl) < 0` with no `(s16)` cast: 2625;
- each scissored word built as `u = OPCODE | X; v = u | Y; w = v;`: 1245;
- the second word of the RDP-half packets through a local: 485;
- the arms' constant alpha in a local assigned in both (`case 0: alpha = 128; ...`): 0. decomp-repair rule
  `repeated_arm_literal_through_local`.

Failed experiments that would otherwise be repeated:

The scissored word as one expression, other spellings of `MAX`, other OR orders, or one local with `|=`; `case 0:
case 2:` sharing one body (the dispatch loses its `slti`); a single alpha local with one arm or before the switch.
A float literal and `extern f32` for the pool's `1.0f`: the extern is wrong (registers move).

What is controlled evidence and what is one function:

One function; the app recorded the exact source and the per-function profile.
