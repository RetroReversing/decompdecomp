---
title: IDO coalesces an advance when the call field is packet-relative
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

An N64 menu handler reads a signed halfword from the state record before
sending a packet later in the function. The target loads the parent into a
saved register, reads the field at offset 0x146, and advances that register
by 0x120 in the first call's delay slot. The fitted C independently referred
to the global for the field and formed a packet pointer from the same global.

Staging a later packet index calculation improved 310 to 245. Loading the
parent into the packet pointer, advancing it in place, and expressing the
call's read as the same signed halfword at packet offset 0x26 gave 245 to 15.
The callback prototype cleanup alone left the baseline score unchanged.
Moving the pointer advance after the call instead scored 405, and saving the
halfword in a local before advancing the pointer scored 200.

The last three rows used a different register for an unsigned controller
halfword and its two masks. Widening the local that holds the halfword to
32 bits gave 15 to 0. Reusing the earlier dead word local or reading the
ordinary table at both masks also scored 0. Merely declaring the controller
table as an array left the score at 15. The app verified linked byte equality
for the explicit array and widened word local across all 79 instructions.
