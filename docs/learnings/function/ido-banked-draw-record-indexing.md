---
title: IDO allocates a draw queue differently through typed record banks
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

An N64 draw queue enqueues one record with three words followed by three
halfwords. The compiler's index products give a 20-byte record stride and
a 5120-byte bank stride. The bank is an unsigned byte and the entry index
is a halfword. The target reloads both after writing the record to increment
the active bank's counter.

Restoring the unsigned fourth argument and halfword store used by a close
sibling took the score from 360 to 110. The equivalent compatible signed
counter view also scored 110. The stack loads establish a signed fifth
argument and unsigned sixth argument.

Declaring the buffer as 256 records per bank and taking
`&table[bank][count[bank]]` gave 110 to 0. Writing the three narrow stores
on one line also scored 0. The app verified linked byte equality for the
40-instruction separate-store form under its existing compiler profile.
The direct donor-style byte expression stayed at 110, an explicit signed
and unsigned roundtrip on the fourth argument gave 125, and the signed
fourth argument stayed at 360. These are comparisons on one function.
