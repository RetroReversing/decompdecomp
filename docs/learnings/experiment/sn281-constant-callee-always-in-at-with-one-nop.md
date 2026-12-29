---
title: No C form of a call to a constant address gives lui $a0; jalr $a0; nop; nop (SN GCC 2.8.1)
kind: experiment
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: observation
date: 2026-12-29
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

Every compiler and flag row, on small copies of the function: 11 call forms (constant, pointer local, the pointer passed
to itself, set in both arms, volatile, record member, inside a loop, a dead loop or `while (1)` behind the call, ...)
under the six SN profiles, KMC 2.7.2, gcc-2.8.1-pm (its own and the SN assembler), EGCS 2.91.66 and GCC 2.95.1, with
`-O0` to `-O3` at `-mips1/2/3` and about 45 single flags where the compiler takes them (`-mlong-calls`, `-mabicalls`, `-fPIC`,
`-mno-split-addresses`, `-fno-delayed-branch`, `-fno-function-cse`, `-ffixed-2`, ...): 6,108 objects, none with two nops
behind the `jalr`. IDO 5.3 and 7.1 (six forms, five levels): `$a3`, `$a1`, `$t7` or `$t9`, one nop at most.
`-mlong-calls` would also turn the target's two direct `jal`s into `jalr`.

Why, from the compilers' source (GCC 2.7.2, 2.8.1; the SN build of 2.7.2 agrees):

- `call_internal1` (`mips.md`) prints a constant callee as `li %@,ADDR; jal %2,%@`, and `%@` is always `$at`.
- The only `nop` instruction C can ask for is `emit_nop` (`stmt.c`), which does nothing unless `optimize` is 0. So
  `if (p) p(); for (...)` does give `jalr $s0; nop; nop` at `-O0`, with a frame pointer and every local on the stack, but
  this target is optimised. The other two `gen_nop` calls (`except.c`) belong to C++ exception regions, which also leave
  a jump, handlers and more calls in the function.
- The assembler's own hazard nops follow loads and `mflo`/`mfhi`, not a `jalr`, and the next address is not 8-aligned,
  so it is no alignment padding either.

What is controlled evidence and what is one function:

The routine is in seven games' projects (nine functions, all from one publisher), and every copy has the same four
instructions, `$a0` included, also in the longer variant that uses `$a0` for a constant just before. Among 503,755
functions with known bytes, `jalr R; nop; nop` occurs in two more: one built at `-O0` (the case above) and one
that sets `$sp` by hand. None is matched in C. The sequence reads as `asm("li $4,0x80300000; jalr $4; nop")` assembled
in reorder mode (a hypothesis: no source is known); `needs_inline_asm` takes a jump with two nops behind it as one form
since decompdecomp #9909.
