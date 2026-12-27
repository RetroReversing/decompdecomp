---
title: Write the three-term subtotal before the fourth double product
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 107-instruction N64 graphics transform reads a four-component vector and
a 4×4 matrix of doubles. Each `lwc1` pair reads both words of a double.
The function stores a complete four-double result in its frame and copies
it through the first ABI argument. A typed vector aggregate return emits
that calling convention and copy.

Replacing partly single-precision draft accesses with typed doubles and an
aggregate return lowered the score from 4951 to 185. The remaining 37
instruction rows differed only in register operands. Each target `add.d`
takes the fourth `mul.d` result as its first operand. Writing the
parenthesized, left-associated subtotal before the fourth product in C
emitted that machine operand order and fixed the register assignments
throughout. Applying the same source change to all four components gave a
linked byte match.

An explicit output pointer and separately assigned input locals tied 185
with the original expression order. Repeated input reads scored 9176 and
copying the whole input vector into a local scored 8355. Adding `-g3` to
the 185-point source scored 675.

The `ido_dot_product_fourth_term_last` rule generated the exact C from the
typed baseline and the generated child independently scored 0. The rule
checks the matrix element type, matching column subscripts and the target
double multiply and add sequence.
