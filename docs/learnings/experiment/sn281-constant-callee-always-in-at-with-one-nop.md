---
title: No C form of a call to a constant address gives lui $a0; jalr $a0; nop; nop (SN GCC 2.8.1)
kind: experiment
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 40-instruction loader that copies a program from the cartridge and jumps to it at a fixed address. Plain C equals the
target everywhere but in the call: `lui $a0, 0x8030; jalr $a0; nop; nop`. sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64.

The source change, and the measured result before and after (scores, the judge used):

None matches (isolated judge). The best plain form scores 560, address-against-symbol rows of the copy loop included:

- `fp = (void (*)(void))0x80300000; fp();`, the same through a static inline that takes the pointer, or `return fp();`:
  560, `lui $at; jalr $at; nop`. GCC folds the constant into the call and the assembler loads it in `$at`.
- the pointer passed to itself (`g((s32) g)`, or an inline that takes the address): 760, the same `$at` call with
  `lui $a0` in its slot.
- `extern void f(void); f();` or the address of a symbol there: 850, a plain `jal`.

Failed experiments that would otherwise be repeated:

All of the above. A matched function that calls through a table (`T[i](x)`) also has a `jalr R`, but with the pointer loaded
and one filled slot: it is no evidence that C makes the four instructions.

What is controlled evidence and what is one function:

One function. The sequence reads as `asm("li $4,0x80300000; jalr $4; nop")` assembled in reorder mode; `needs_inline_asm`
takes a jump with two nops behind it as one form since decompdecomp #9909.
