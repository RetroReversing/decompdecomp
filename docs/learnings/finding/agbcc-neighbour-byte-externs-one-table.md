---
title: agbcc: two constant bytes with a pool address each, one register off: elements of one table 32 bytes or more in
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 152-instruction GBA number drawer whose two calls each pass one constant byte from ROM. The two bytes are neighbours,
and the target loads each one's full address from the literal pool: `ldr r0, =A; ldrb r2, [r0]` in one arm and
`ldr r1, =A+1; ldrb r2, [r1]` in another. The draft named each by its address, `D_A[0]` and `D_A1[0]`. Score 20, four
register rows: the second address in `r0`, not `r1`, and the constant 1 stored to the stack after the call in `r1`, not `r2`.

Reading both as elements of the table that a matched neighbour already indexes, `TABLE[0x2C]` and `TABLE[0x2D]`, is
exact (20 -> 0, the app's judge). Two pool words do not mean two symbols.

What decides it, read from the `-da` dumps: after cse both reads share one pool word for `TABLE`, and the loop pass writes
each back as a pool word of its own (`TABLE + 0x2C`, `TABLE + 0x2D`). The code is the same as with two symbols, but the list
of insns reload spills for is not. That the register round then moves by one is inferred; reload's choices were not traced.

What does not work, same judge:

- only one of the two through the table: 795 or 1210 (an `adds` for the offset stays);
- a base less than 32 bytes before them (1, 4 or 8): 315; 32, 44 and 56 bytes are exact (`ldrb`'s immediate ends at 31);
- the second byte as `D_A[1]`: 165;
- a local pointer or byte, a scalar extern, a `u16` prototype (earlier attempts): 20.

One function. decomp-repair's rule `thumb_neighbour_byte_externs_as_one_table` writes it with a base 32 bytes back. Look
first for a matched neighbour that indexes a table just before the address: that is the real name.
