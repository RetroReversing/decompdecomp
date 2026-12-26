---
title: IDO 7.1 schedules a constant halfword store ahead of the preceding global copy
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-26
---

A 23-instruction N64 message sender loads a global halfword, writes a constant at offset zero
and copies the loaded value to offset two. The target uses `lhu $t6`, `sh $t7, 0($a1)` and
`sh $t6, 2($a1)`. A saved C local held the load in `$v0` and moved all of the subsequent
temporary assignments down one register. The app's exact judge scored it 50.

Move the read into the offset-two store and put that statement ahead of the offset-zero store:

```c
message = buffer + offset;
*(u16 *)(message + 2) = globalValue;
*(s16 *)message = command;
```

The two halfword stores cover disjoint bytes. The compiler still emitted the constant store
first and used the target registers. The app verified a 50 to 0 improvement at the same profile.
The rule `ido_inline_halfword_store_before_constant` reproduces this edit.

Inlining alone with the offset-zero store still first scored 610. Moving only the buffer pointer
assignment before the read scored 50, as did expressing the message and owning object as records
while keeping the value in a local. The `-g3` trial scored 170 and the `-mfp64` probe did not compile.

The isolated comparison is for one function. The exact pass responsible for register allocation
was not measured.
