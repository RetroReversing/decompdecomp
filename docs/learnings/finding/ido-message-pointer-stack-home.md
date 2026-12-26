---
title: IDO 5.3 declaration order moves a live message pointer's stack home
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 47-instruction N64 state transition saves its message pointer before a queue call and restores it
afterward. Other state transitions in the same region pointed to an IDO 5.3 MIPS I profile. The
stored candidate scored 162 under its original IDO 7.1 MIPS II settings. It scored 2 under IDO 5.3,
with only the pair of stack offsets different: `sw $a1, 0x20($sp)` and `lw $a1, 0x20($sp)` where the
target uses `0x24($sp)`. Both already used a frame of 0x28 bytes.

The declarations were the halfword value, the message pointer and a table-address pointer.
Declaring the message pointer first, followed by the halfword and the table pointer, scored 0.
Moving the table pointer ahead of the message pointer instead still scored 2. It recovered
the 0x24 spill and reload but enlarged the frame to 0x30 bytes. No body edit was needed.
The app reverified and saved the exact source and per-function profile.

A second function from the same N64 game, a 48-instruction Controller Pak query, saved a
file-description pointer across `osPfsNumFiles`. The original IDO 7.1 MIPS II profile scored 1072.
Under the same IDO 5.3 MIPS I profile, the candidate scored 2 because its pointer used stack offset
`0x28` instead of `0x2C`. Declaring the pointer ahead of the status word recovered both rows in
the unchanged 0x30-byte frame. The app recorded 0 for this function too.

The existing `declaration_front` repair generates the exact source from both candidates scored
at 2. These measurements compare declaration orders with a fixed body and compiler profile.
