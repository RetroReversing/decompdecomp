---
title: IDO 5.3 assigns a widened selection local and its record address different registers
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-27
---

An 86-instruction N64 menu state update loads an unsigned halfword
selection, compares it with a signed halfword from a menu record and
writes the selection back on one path. The target uses `$v1` for the
selection and `$a0` for the record address. The saved candidate used
`$a0` and `$a1` for those values, respectively. Nine register rows
differed across the comparison, writeback, and following reload.

Widening the unsigned-halfword source local to `s32` gave the target
registers. The unsigned global still loads with `lhu`, and the record
field still loads with `lh` and stores with `sh`. All values from the
unsigned global fit in a signed word, and the halfword destination
keeps the original conversion.

The app recorded **45 → 0** on
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`
with one child from the existing `narrow_widening` repair. Typed
state-record views alone scored 50. Naming the later signed record
index and reusing it for the table lookup scored 245. These controls
are from one function.
