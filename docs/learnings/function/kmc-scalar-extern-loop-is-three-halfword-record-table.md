---
title: A loop over a table of 6-byte records that the draft declares as one scalar halfword (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 29-instruction loop that passes each record's first halfword to a call until one is 0. Each element is loaded through the
symbol's own low half (`sll 1; addu; sll 1; lui $a0, %hi(D); addu; lh $a0, %lo(D)($a0)`). The saved best had
`extern s16 D;` with `f((&D)[i])` and the test `(&D)[i * 3]`: 421, and a wrong program (the call reads another element).

Source, the type its matched neighbour already used: `typedef struct { s16 a, b, c; } Rec; extern Rec D[];` with
`for (i = 0; D[i].a != 0; i++) f(D[i].a);`: 0 at the first compile (app's judge). `for`, `while`, `do` and `goto` forms, and a
`u8` counter or an `s32` one masked with 0xFF, are all 0.

The declaration matters by itself: with both subscripts right but still `(&D)[i * 3]` the score is 6, a frame 8 bytes too
large. From m2c's draft (1712), the declared rows give 200, one row: `move $v1, $zero` for `andi $v1, $s0, 0xff`, because m2c
works the index out one pass ahead from a literal 0. The masked counter written at each use gives 0.

decomp-repair #6484: `scalar_extern_scaled_subscript_rows` (421 -> 0), `m2c_scalar_extern_three_halfword_rows` and
`m2c_rotated_masked_index_do_while` (1712 -> 200 -> 0). Before them `prove_chain` found no improving child from either.
