---
title: An IDO matrix workspace can start after the source record lookup
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 174-instruction N64 transform derives its source record address, builds
three matrices, concatenates them through a fourth matrix, and applies
the result to two vectors. Four naturally eight-byte-aligned matrix locals
and three scalar float outputs occupy the working part of a 0x148-byte
frame.

When all workspace locals were declared at function scope, the compiler
put every one of them eight bytes above its target offset. The 24 affected
instructions were the only differences. Keeping the record pointer at
function scope and opening a block for the existing matrices and outputs
after the record address assignment moved all 24 references by eight
bytes. The frame size, saved registers, and entire instruction stream then
matched at score 0.

Scoping only the three float outputs tied at 24. Replacing the four
matrices with an aligned array or a single record also tied at 24, as did
moving the scalar declarations before the matrix declarations. Making the
output scalars an array changed surrounding instructions and scored 471.
The unscoped source scored 996 under IDO 5.3 `-O3`, 603 with `-g3`, and
98 under IDO 7.1 `-O2` with equivalent MIPS I settings. These are controlled
comparisons within one function, with workspace storage types and all
arithmetic held unchanged for the successful scope edit.
