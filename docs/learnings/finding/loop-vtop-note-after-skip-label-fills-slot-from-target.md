---
title: A skip branch gets a beql with the for loop's step only when LOOP_VTOP directly follows its label
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 38-instruction glyph column (a walk over halfwords to a zero terminator, entries of -1 skipped), stuck at 300 through
about 110 spellings. The target has `beql $a0, $s3, <step>` with a copy of the cursor's `addiu $s0, $s0, 2` in the slot;
ours had `beq` with the call's `sll $a1, $s1, 16` from the fallthrough. Everything else agreed.

Why (GCC 2.8.1 reorg.c, sched.c and jump.c read; the notes seen in the `-da` dumps of the SN build): an EQ branch is
predicted not taken, so its slot is filled from the fallthrough first. `mostly_true_jump` returns 1, and the target
thread goes first, when the note directly after the branch's target label is `NOTE_INSN_LOOP_VTOP`. Its scan forward
steps with `PREV_INSN`, so it looks at that one note only. Three things decide it:

- jump.c's `duplicate_loop_exit_test` makes the note, so only a loop with its test at the top (`for`, `while`) has it; an
  `if` round a `do { } while` never does.
- The note starts out before the exit test, below the steps. sched.c gathers a block's loose notes at the block's
  head, which puts it up at the label, in their original order. Steps written in the body stand before
  `NOTE_INSN_LOOP_CONT`, which then comes first and hides the VTOP; steps in the `for` header stand after it.
- An insn combine deleted leaves a `NOTE_INSN_DELETED` that keeps its place too. `y += 8` on an `s16 y` is two insns
  merged into one, and the leftover note stands first. An `s32 y` steps in one insn and leaves nothing.

The source change, and the measured result before and after (scores, the judge used):

`s16 y; .. p = T; if (T[0] != 0) { do { .. p++; y += 8; } while (*p != 0); }` written as `s32 y; .. for (p = T; *p != 0; p++, y += 8)
{ .. }`, the callee's parameters still `s16` (they give the `sll`/`sra` at the call): 300 -> 0, app judge byte-identical.
decomp-repair rule `sentinel_walk_for_word_step`.

Failed experiments that would otherwise be repeated:

- the `for` with `s16 y`: 300; `s32 y` with the guarded do-while: 300
- `s32 y` and `for (; *p != 0; )` with the steps at the end of the body: 300
- no difference, all 0: the two steps in either order, `x` as `s16` or `s32`, `*p` read once into a local or twice

What is controlled evidence and what is one function:

The variants above are a controlled comparison on one function. The compiler source read is the public 2.8.1; that SN's
build follows it is inferred from its dumps and from these results.
