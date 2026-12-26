---
title: IDO keeps the unsigned mask when forwarding a cleared halfword to a call
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-26
---

An N64 gameplay record initializer cleared a halfword and made three disjoint
stores before its first call. The saved source passed a literal zero to that
call. This produced `move $a1, $zero` where the target issued
`andi $a1, $zero, 0xffff`. The literal passed the same value at runtime,
but the instruction differed.

A matched neighboring initializer passes the corresponding unsigned halfword
from the same record layout to the same callee. Reading that field here also
resolved the difference. The plain unsigned halfword read, a cast of the signed
halfword read to `u16`, and a read after declaring the store itself unsigned
all improved 200 to 0. The read has no intervening store to its two bytes.
The app verified linked byte equality for the 55-instruction function under
its already-active compiler profile.

An explicit bitwise mask on the signed read scored 525. Staging the read or
assignment in a local scored 120, moving the store to an assignment in the
call scored 60, and widening a byte read scored 415. An earlier attempt with
a masked literal still emitted the move. These controls isolate the narrow
read in this call expression. The same store-forwarding effect was observed
for byte returns in [IDO stored field constant return](ido-o2-stored-field-constant-return.md).
