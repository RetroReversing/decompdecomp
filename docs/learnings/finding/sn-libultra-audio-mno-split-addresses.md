---
title: SN GCC 2.8.1 libultra audio players need -mno-split-addresses
kind: finding
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

Three N64 audio-library handlers (sound player event handler, 275 instructions; sequence player voice handler,
335) from one game. Both exact profiles were `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
-mno-split-addresses`. The target's sign of it is a jump table or a float constant read as `lui $at; addu $at, $at, $v0;
lw $v0, lo($at)` (or `lui $at; lwc1 $f20, lo($at)`), where split addresses build `lui; addiu` into a register first.

Before and after (app judge): the event handler 2505 -> 1430 by the flag alone, then 0 with source edits; the voice
handler 3041 -> 310 by the flag, then 0. The same source scored 3225 to 41024 under KMC GCC 2.7.2, gcc 2.8.1-pm,
2.95.1 and egcs, including the KMC `-O1` profile the voice handler had been assigned.

Source shapes that completed them, written from the published libultra players: `u8 pan` for the clamped pan, a
separate volume local for the later `switch` cases, and the tremolo byte stored through a local pointer to the member
(decomp-repair rule `converted_byte_member_store_pointer`).

Not to be assumed: the other functions of the same library matched under `-mfp64` and `-fno-expensive-optimizations`
profiles, so try the flag per function.
