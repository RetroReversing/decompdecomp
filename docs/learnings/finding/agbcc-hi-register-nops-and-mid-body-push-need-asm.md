---
title: agbcc can print neither mov r8, r8 nor a push or pop in a function's body, so those rows are asm
kind: finding
compiler: agbcc, old_agbcc
evidence: verified
date: 2026-12-24
fix: Three `mov r8, r8` in a row, or `mov r0, ip; push {r0}; bl; pop {r0}; mov ip, r0` around one call, come from an asm statement: write the rest as C, show those rows with needs_inline_asm (no_effect, saved_around_call, pc_call), and once the user allows inline assembly for the function (its brief says so) put just those rows in one.
---

What the function (or case) looked like and the exact compiler and flags:
Two signs in one GBA game (`old_agbcc -mthumb-interwork -O2`), both in or next to its sound library:

- `adds r3, r3, #0` and three `mov r8, r8` between two DMA control writes, in three functions
  (gba-sound-library-dma-delay-is-inline-asm);
- `mov r0, ip; push {r0}` before one call and `pop {r0}; mov ip, r0` after it, in a function that never uses r12
  itself and whose callee does not use it either.

A halfword scan of the whole ROM finds the first sequence three times and each half of the second once. Several "asm only"
claims on this game were wrong (agbcc-dead-noreturn-call-keeps-beq-on-b), so these two were read through the compiler's source.

Why no C gives `mov r8, r8` (agbcc's `gcc/`; both compilers are built from it):

- The `nop` pattern in `thumb.md` prints that text, but its body is `(clobber (const_int 0))`, and `final_scan_insn`
  (`final.c`) prints nothing for a CLOBBER. Its one caller, `emit_nop` (`stmt.c`), also does nothing above -O0.
  Labels and empty loops at -O0, where it does run, print no instruction.
- The other way to print it is a register move from r8 to r8. Above -O0 every such move is deleted: by
  `reload_cse_regs`, and by `delete_noop_moves` in the jump pass after reload. After that pass only the literal pools
  are placed. The same goes for `adds r3, r3, #0`.
- At -O0 those two passes don't run. The function never writes r8, so its C would have to read a variable that was never
  set, and r8 would have to be a call-used register, since the function does not save it. That is not a C reading of it.
- It is not alignment padding: the delay ends on an 8-byte boundary in two of the functions and not in the third.

Why no C gives the push and pop:

- No pattern in `thumb.md` prints `push` or `pop`. Only the prologue, the epilogue and two macros in `thumb.h` that nothing
  uses do. Outgoing stack arguments and values saved around a call go through `str` and `ldr` on `sp`.

The source change, and the measured result before and after (scores, the judge used):
In plain C the DMA setup function stays at 700 and the r12 one at 710 in the app's judge. Every row that differs is
one of these instructions, or a pc-relative load or `bl` moved by the missing 8 bytes. With inline assembly allowed for the function
(`asm_allowance.py`, the user's switch on the function's page) and only those rows in asm statements, 4 instructions in
each function, all four score 0 in the app's judge (byte-identical after linking). Without the allowance the same four
sources are refused before they compile.

A third case, in four more functions of the same library built with `agbcc -mthumb-interwork -O2`: a call into code copied
to RAM that sets its own return address, seven instructions in one statement:
`mov r1, FN; ldr r0, ARGS; mov r2, pc; add r2, #5; mov lr, r2; bx r1; nop`. With the allowance, that profile applied to
each function and the rest in C, all four score 0 (`try_compiler`, `suggest`, the compiler comparison and applying a
profile all take such C).

Failed experiments that would otherwise be repeated:

- -O0 with `-fomit-frame-pointer`, `register` locals, `x = x;`, `x = x + 0;`, labels and `while (0) ;`: no nop and no self move.
- The other compilers offered for a GBA game: agbcc has the same `thumb.md`, and agbcc_arm refuses `-mthumb`. The C++ compiler
  (agbcp) was not run; it was left out because the target is C.

What is controlled evidence and what is one function:
The rules are read in the compiler's source and hold for any function; the small -O0 to -O2 compiles agree. The rows are
eight functions of one game, matched on a copy of its project. The allowance changes what may be submitted, never the judge.
