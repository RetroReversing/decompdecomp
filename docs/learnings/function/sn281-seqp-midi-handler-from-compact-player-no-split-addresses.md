---
title: The sequence player's MIDI handler from the matched compact player's, and -mno-split-addresses for its last nop
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mno-split-addresses -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: libultra's `__handleMIDIMsg` of the sequence
player (546 instructions, a debug build with its asserts), saved at 3572 as a fitted m2c draft whose synthesizer calls
lacked their first argument. The compact player's handler, 95% alike, was matched.

The source change, and the measured result before and after (scores, the judge used): the matched compact handler with the
type assert added at the top, the note-duration block taken out and the unused effect controllers (20 to 27 and 93) as
one empty group of cases: 2005. `sound->envelope->attackTime` read again for the decay event's delay, where the compact
player passes the local: 100. The last row was a `nop` in the slot of `bnez` before the assert's `lui $a0`:
`-mno-split-addresses`, applied for this function only: 0 (the app).

Failed experiments that would otherwise be repeated: ten spellings of that assert and of the case order all kept the 100.
Compare the matched sibling's own profile before the C: it already had the flag.

What is controlled evidence and what is one function: the flag alone is 100 -> 0 on unchanged C. See also
`finding/no-split-addresses-shows-in-offset-loads-and-nop-slots.md`.
