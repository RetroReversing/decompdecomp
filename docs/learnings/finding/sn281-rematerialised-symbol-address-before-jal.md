---
title: sn281 rematerialised symbol address before jal
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
A list-walking sound update (128 instructions), `sn-n64-281 -G0 -mips3 -O2 ... -mfp64`. The target has
`lui $a0; addiu $a0; jal; nop` for a plain symbol argument, where GCC normally puts the `addiu` in the delay slot.

The source change, and the measured result before and after (scores, the judge used):
- the address held in a local set before the preheader (`player = sndPlayer;` ... `f(player, x)`): the local gets no
  register, reload emits an unsplit `la` and the slot keeps its `nop` (590 to 15, with the two edits below in place).
- shared tail written in both arms of the `if`, and the record base written as a macro at each use (1537 to 590).
- one local holding a semaphore's address for the wait and the post: 15 to 10.

Failed experiments that would otherwise be repeated:
Passing the symbol directly in any spelling (array, int, function, volatile record) keeps the `addiu` in the slot.
Fences, flags and other compiler builds did not give both `lui $s0` and the `$a0` base temporary; the function is
open at 10.

What is controlled evidence and what is one function:
One function; the reason given for the `nop` (reload rematerialising the address) is a hypothesis.
