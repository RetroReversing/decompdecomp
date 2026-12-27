---
title: IDO reuses a literal across a chained halfword and byte store
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 23-instruction N64 state handler snapshots the address of a short array before calling a predicate. On success it writes the same positive constant to an array element and a byte member, then sets a callback. The target loads the constant once and uses the same register for `sh` and `sb`.

The saved offset-based source scored 40. Using a typed record and separate assignments scored 565. Chaining the signed halfword and byte stores scored 110. It emitted an extra `lh` before the byte store. Using the corresponding unsigned halfword lvalue in the chain removed that reload and reached 0. The same record layout and unsigned access were established independently in the matched callback.

The literal fits both the signed halfword and unsigned byte, so either halfword view stores the same value. Test the signed and unsigned forms with the same declarations, statement order, and compiler profile to isolate selection of the reload.
