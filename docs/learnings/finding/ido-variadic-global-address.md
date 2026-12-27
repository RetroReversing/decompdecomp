---
title: IDO leaves a nested global address in the unused variadic register
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 44-instruction N64 initializer copies a controller number through a nested record, formats a label with one integer conversion, then updates state fields and a callback. The target materializes the address of a global pointer in `$a3`, stores the nested pointer through it, and leaves the address resident at the formatting call. The literal format consumes the promoted integer in `$a2`.

The saved source included the global address as an extra argument to a fixed-arity declaration and scored 45. With the genuine variadic declaration and callback typing, the offset-based source scored 350. Reading back through the newly assigned global supplied the missing address computation and scored 110 with the same opcode sequence. Declaring both records and using their typed members directly scored 0. A separate assignment to the nested global and an assignment expression both scored 0. Holding the nested pointer in a local scored 390, and holding the containing record in a local scored 135.

Verify which arguments a literal format consumes before assigning meaning to a live argument register. Here the address in `$a3` follows from the typed global store and field read, while the correctly declared format call has three source operands.
