---
title: IDO -g3 keeps $ra's store and load at the frame's edges; near-misses in prologue order only are the debug level, not the C
kind: finding
compiler: ido-7.1 -O1 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712 -g3
evidence: verified
date: 2026-12-21
---

What the function (or case) looked like and the exact compiler and flags:

An 84-instruction N64 initialiser (five calls, a few field stores, two float compares) whose saved C was right at 20
under `-O1 -mips1`: the only two rows were the prologue's `sw $ra, 0x14($sp)` and `sw $a0, 0x20($sp)`, the target
storing `$ra` first.

The source change, and the measured result before and after (scores, the judge used):

None: the same C with `-g3` added to the function's flags went 20 -> 0 (`fast_judge.py --flags=-g3`, then the app's
`compiler_experiments` trial applied with `suggest`). `-g` and `-g1` turn the optimiser off (1630).

A small program under IDO 5.3 and 7.1, `-O1` and `-O2`, shows what `-g3` changes, the same in all four:

- without it the scheduler moves the prologue's `sw $ra` down past the argument's home store and the first statements,
  moves the epilogue's `lw $ra` up into the last statement, and fills `jr $ra`'s slot with `addiu $sp`;
- with it the scheduler leaves those where the code generator wrote them: `sw $ra` comes right after `addiu $sp, $sp, -N`, and the end reads `lw $ra; addiu $sp; jr $ra; nop`. Call
  delay slots are still filled, and `-O2` still allocates registers.

The rest of the same game: of its 87 open IDO functions with the lowest saved scores (15 to 250), the saved C of 56 was
exact with `-g3`: 50 of 78 under their own `-O` flags plus `-g3`, and 6 of 9 whose profile was `-g`, judged with `-O1 -g3`
in its place (all nine came closer). Of the other 28 `-O` functions 9 came closer, 9 stayed and 10 got worse. They are
`-O1` and `-O2`, IDO 5.3 and 7.1, so the debug level is tried on whatever profile the function has, and code that looks
like `-g` may be `-O1 -g3`.

The app now tries it by itself: `debug_flag_variants` gives IDO's `-g3` (the flag preflight, the autopilot's flag probes,
`search_flags`, the compiler comparison), and compiler detection scores an IDO near-match under it first.

Failed experiments that would otherwise be repeated:

Under plain `-O1`, all 20: IDO 5.3; the opening brace on its own line; a K&R parameter; an `s32` return; an `s32`
parameter; the callee's float parameter typed `f32` (`1.5f` for `0x3FC00000`). The whole head on one line with the
first call: 80.

What is controlled evidence and what is one function:

The four-way comparison is controlled (`tests/test_profile_detection.py` holds the smallest form of it). The counts are
one game's saved C, judged in isolation. The order alone is no proof of `-g3`: matched functions without it also store
`$ra` first when nothing lets the scheduler move it. ugen's
listing (`-Wc,-l,func.s`) of the small program is the same with and without `-g3`, `$ra` stored first, so the assembler
(`as1`) does the moving.
