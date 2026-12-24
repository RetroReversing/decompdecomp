---
title: A per-function KMC profile hid an SN 2.8.1 match that the project default gives
kind: finding
compiler: SN GCC 2.8.1 -O2
evidence: observation
date: 2026-12-24
---

What the function looked like: a 61-instruction event handler of an N64 game whose project default is SN GCC 2.8.1
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`, but which sat open on a per-function
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` profile (saved best 545). The target splits addresses: `lui $v1;
addiu $s0, $v1; lw $a1, %lo(x)($v1)`, with a `lui` of the other arm's address in a branch's delay slot.

The source change, measured by the app's judge: the same saved best under the project default, 420; its plain form
(the `do { } while (0)` fence opened), 10; then decomprepair `pointer_argument_local_after_call`, 0. No new repair was
needed. A hand-written typed `switch` is also 0 under the default.

Failed experiments that would otherwise be repeated: many spellings of the virtual-call arguments under KMC 2.7.2
(545-1195); KMC 2.7.2 rejects `-msplit-addresses`, so that shape points away from it. `gcc-2.8.1-pm
-msplit-addresses` got to 1 (it writes moves as `daddu`), and SN's assembler rejects `%hi` from that pairing.

What is controlled evidence and what is one function: one function. Judge an open function on a per-function profile
under the project default too.
