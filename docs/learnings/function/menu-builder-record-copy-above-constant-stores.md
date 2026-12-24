---
title: menu builder record member copy goes above the constant stores
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 269-instruction N64 menu builder, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. It fills
16-byte records (string, message, callback, type) in a global array with a counter, through three `switch` jump
tables. The extent first listed was 519 instructions: eight functions run together (vtable methods behind
`jr $ra; addiu $sp`, then frameless setters), and its saved best emitted 190 of them.

The source change, and the measured result before and after (scores, the judge used):

Splitting the extent, then a plain typed rewrite (typed record array, `switch` with cases written in the jump table's
target order, `n++` inside each arm of the last switch, `this->message` as a member) scored 205 on the first compile.
The 6 rows left were `lw $a0, K($s3)` sitting before the `addiu`/`li` of two constant stores: writing
`rec[n].message = this->message;` above `rec[n].callback = f; rec[n].type = 12;` gave 0 (judge and app agree).

Failed experiments that would otherwise be repeated:

`prove_chain` from the 205 source reached 60 (`store_value_before_stores`, a local holding the member) within its
400-variant cap; the whole statement had to move. JSON rule `field_load_above_constant_field_stores` does that.

What is controlled evidence and what is one function:

The rule's child on the 205 source is the exact source; the statement order is one function's evidence.
