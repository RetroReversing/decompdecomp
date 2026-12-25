---
title: A float member compared with the integer 1 keeps its constant out of the arithmetic's 1.0f (IDO -O2 sound emitter)
kind: function
compiler: ido-7.1 / ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

A 322-instruction N64 sound-emitter update: it copies the listener's matrix to the frame, gets the squared distance to
a point or a segment, then stores the emitter's volume, pan and pitch. Exact (0 with the app's judge and accepted by
the app) under ido-7.1 and under ido-5.3 alike.

What the target showed: `lui $at, 0x3F80` made again in several blocks, beside a `c.eq.s` against 1.0f, with no float
register holding the constant across them. With `if (x != 1.0f)` IDO shares one constant between the tests and the
`1.0f + pan` of the same function and colours the rest of the function around it. `if (x != 1)`, an integer literal
against the float, has the same value and keeps the test's constant apart.

Measured on the clean source, each step from the one before:

- an empty `else if (flags & 1) { }` arm for a branch the target makes to nothing: 6241 -> 5002 (the distance is left
  unset there, which is what the game does);
- the pitch member stored before the pan at the end: 4912;
- `!= 1` for both `!= 1.0f` tests: 35;
- the converted integer member (`cvt.s.w`) read after the two float members of the same record: 0.

Equivalent: keeping `!= 1.0f` and writing the additions with the integer instead (`1 + pan`) also gives 35 at that step,
so either side can be the integer. Failed: ido-7.1-ncc, 5104 on the 4912 source.

From m2c's untouched draft (13536) the shapes that mattered most, given as where the finished chain ends without each:
the integer literal 4877; the matrix's translation row copied to locals above the branch 2150; vector components read
back from the vector after its address was passed 2101; an early store order (float copy before the constant stores)
765; a default written in an `else` arm 620; spill slot and register copies under one name 295; the table behind a word
global as records, `G[i].f[n]`, 128.

For m2c drafts: a temp that only holds a shared mask, a table row's address or a member is written out at each use,
since the declared local takes a frame home though IDO never stores it. It holds only when m2c gives the row no spill
slot and nothing is written through it: elsewhere in the same game writing the row out made drafts far worse
(350 -> 5095).

The decomp-repair rules are in RetroReversing/decomp-repair#5909 (`float_one_compare_integer_literal` and the
`m2c_*` rules named there).
