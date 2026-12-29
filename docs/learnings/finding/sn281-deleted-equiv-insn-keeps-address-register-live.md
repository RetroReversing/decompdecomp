---
title: The address a loop rematerialises is written from the record base, so its deleted set-up keeps the base's source register live (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
The list-walking sound update of `sn281-rematerialised-symbol-address-before-jal`, `sn-n64-281 -G0 -mips3 -O2 ... -mfp64`.
Target: `lui $s0; addiu $s0, $s0; move $a0, $s0; jal; ..; addiu $a0, $s0, -0x1C40; lw 0x7C($a0)`. Ours put the record
base back into `$s0` (`addiu $s0, $s0, -0x1C40`, 15), or `lui $v0; addiu $s0, $v0` with one lock local for both calls (10).

The source change, and the measured result before and after (scores, the judge used):
The address passed in the loop (`lui $a0; addiu $a0; jal; nop`) is a member of the same record: `player = (char *) SND + 0x84;`
after the first call, not `player = sndPlayer;`, and the lock passed by its symbol both times: 15 to 0 (the app's judge).
The local is a constant (REG_EQUIV) live over the loop and gets no register, so reload rebuilds it at the call and
deletes the insn that set it. Until then that insn reads the lock's register after the base is made, so the base conflicts
with `$s0` and takes `$a0`. Right before the loop or two statements earlier: the same.

Failed experiments that would otherwise be repeated:
The same expression before the first call (1310) or written in the call in the loop (410); the symbol in the call (585);
`do { } while (0)` round the whole section, with or without the lock local (10 and 15).

What is controlled evidence and what is one function:
One function, read from the allocation dumps (the preference for `$s0` and the missing conflict) and the GCC 2.8.1
sources. The lead to reuse: a register that must be still live, with no instruction left that reads it, was read by an
insn reload deleted; look at the addresses rebuilt inside the loop and work out whether they lie in the same record.
