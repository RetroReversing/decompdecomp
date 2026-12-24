---
title: pointer table slot through a local base
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 91-instruction N64 function stores a record's address into a slot of a global pointer table, then keeps using the
record. The target builds the table's address first (`lui; addiu` into `$v0`) and the scaled index into `$a0`
(`sll; addu $a0, $a0, $v0`). The machine draft was recorded under KMC GCC 2.7.2; plain C under sn-n64-281 was close.

Source change, judged by the app's exact judge:

- `T **slot = &table[i];` with `table` the global array: 60 (the index is shifted before the address is built).
- `T **slot = table; slot += i;` or `slot = &slot[i];`: 20 (the two registers swapped).
- `T **base = table; T **slot = &base[i];`, then the record's address in its own local and `*slot = p;`: 0.
- The store written through a subscript (`table[i] = p;`) lets the next global read be scheduled above it.

Repair: decomp-repair rule `element_address_array_base_local`, extended to arrays of pointers (decomp-repair #5494);
its child for the slot site alone is the exact one.

Failed: reusing the unused first parameter for the slot address also gives 0 with some spellings, but is not needed.
One function; the register explanation is from `explain_regs.py` and is not checked in the compiler source.
