---
title: Table-building loop kept test-at-top: while with break, record pointers in the arguments, symbol argument through a local
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -O2 -mips3
evidence: verified
date: 2026-12-24
---

A 120-instruction function with two loops over a count in a word global: the first fills a table of 0x10-byte rows from
0x1C4-byte records (`strcpy` of a name, two callbacks chosen by an `if`, a flag-dependent count), the second calls a
function for each element. Both loops test at the top (`lw; slt; beqz`) and end in `j`, under
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64` (`-mfp32` alike). KMC GCC 2.7.2 scored 8140 at best.

Measured with the isolated judge, then accepted by the app (score 0):

- `for` loops: 4340. `i = 0; while (1) { if (i >= n) break; ...; i++; }` for both: 1785. `for (i = 0; ; i++)` with the
  same `break` does not do it (4340). The library's `loop_else_break_all` makes this step.
- The record's name passed as `strcpy(dst, (p = &recs[i])->name)` and the later flag read as `recs[i].flag`: the givs
  are then set up in the target's order with one stepped record pointer (`addiu $a1, $s2, 0x14`, `lbu 0x1b9($s2)`).
- The one store to a second table through `t = &other[i]; t->visible = 1;`: without it the address gets a stepped
  pointer of its own and a saved register the target does not spend (535).
- A separate counter for the second loop (55 with one shared counter).
- A two-value field written by a `switch` on the byte (`case 0:`, `default:`); a `?:` scored 75.
- The fifth argument, an array symbol the loop also stores, passed through a local set at the head of the function: the
  target builds it in the reload register (`lui $t0; addiu $t0; sw $t0, 0x10($sp)`); written in the call, `$v0` (290).

One function, so each point is an observation about this shape. The record pointer, element pointer and symbol local are repair rules
(`loop_call_member_argument_element_assigned`, `loop_indexed_record_store_element_pointer`,
`loop_symbol_stack_argument_local`).
