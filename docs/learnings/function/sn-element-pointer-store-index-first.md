---
title: SN GCC computes the scaled index before the table address for a store through an element pointer
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 74-instruction N64 function ending in a store of a symbol's address into a member of a global record array,
`table[index].member = data;`. The target computes the scaled index first, then the table address, then adds them and
stores at the member's offset (`sll; addu; sll; subu; sll; lui $v1; addiu $v1; addu $v0, $v0, $v1; .. sw $v1, 0x34($v0)`).
The direct subscript builds the table address first. sn-n64-281, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):
`{ T *p = &table[index]; p->member = data; }`: 3030 -> 0 on the app's judge, this edit alone. It is the decomp-repair
rule `global_element_member_pointer_store`.

Failed experiments that would otherwise be repeated:
`(index + table)->member = data;` and `(&table[index])->member = data;` scored 3030 (no change), and so did a byte-array
declaration cast to the record type. In the same function, an exit test at the top of a counted loop with a `j` back needed
`while (1) { if (i >= n) break; ...; i++; }`: `for (i = 0; i < n; i++)` rotates the loop and scored 835 worse.

What is controlled evidence and what is one function:
One function; the spellings above were each judged against the same source.
