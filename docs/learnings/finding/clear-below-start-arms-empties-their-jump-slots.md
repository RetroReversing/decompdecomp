---
title: Two arms that end in j LOOP_TEST with an empty slot: the walk's clear stands below the arms
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 62-instruction N64 list unlink, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. An `if`/`else` picks where a walk
starts, then `while ((cur != 0) & (cur != node)) { prev = cur; cur = cur->next; }`. The target clears `prev` in the
branch's slot (`beqz $v0, ELSE; move $a1, $zero`) and ends both arms in `j LOOP_TEST` with nothing from the loop test
in the slot (`lw $a0; j; nop` in one arm; in the other the assembler moved the arm's own last load there). With
`prev = 0;` above the `if`, reorg copies the loop test's first instruction (`sltu` or `xor`) into both jumps' slots.

The source change, and the measured result before and after (scores, the judge used):

`prev = 0;` moved below the `if`/`else`, just before the loop. App judge: byte-identical.

- saved best 600; the clear moved 80; the `&`'s null test written first as well 0
- the null test first without the move: 810
- m2c's draft 1025; both edits 805; then the library's `goto_backward_loop` 0

decomp-repair rule `clear_below_if_else_before_loop` (#6339) offers it as one child. `prove_chain --families all` had
nothing below 600 in all 900 children of the saved best before it.

Failed experiments that would otherwise be repeated:

- `prev = 0;` at the end or at the head of both arms: 810, as above the `if`.
- `for`, `goto`, `&&` for `&`, a truth test, a ternary for the start: all compile alike (810). `while (1)` with a
  `break`: 1690. A loop of its own in each arm: 2160.

What is controlled evidence and what is one function:

One function. Hypothesis from the source's shape and reorg.c, not traced: the clear heads the block both arms jump to,
so it is what goes into the branch's and the jumps' slots, and `relax_delay_slots` then drops it from the jumps as
redundant with the branch's copy, too late for them to be filled again. An empty slot on a jump whose target starts
with an instruction that could fill it is the sign to look for: something redundant stood at the head of that block.
