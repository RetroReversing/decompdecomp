---
title: a loop accumulator that outlives the counter takes the entry branch's slot
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
families: pointer_member_chain_one_local, post_loop_counter_stage
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 1412-instruction N64 strip drawer (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`) with two alike loops
`alpha = 0; for (i = 0; i < n; i++) { ..; alpha += step; }`. In the first the target has `move $s0,$zero` (the counter)
right after the division and `move $t1,$zero` (the accumulator) in the delay slot of `beqz $s7`; ours had them the
other way round. Later, `lw $v1, 0x148($s4); lw $v1, 0x18($v1)` came out as `lw $v0, ..; lw $v1, 0x18($v0)`.

The source change, and the measured result before and after (scores, the judge used):

- 215 -> 70: the first loop's accumulator is a local of its own that is assigned again after the counter's last loop (a
  constant count, `x = 12; G += x;`, no instruction added). It is the mirror of `post_loop_counter_stage`
  (docs/learnings/finding/counter-staging-makes-cse-keep-the-counter-zero.md): cse tests the register of the class
  with the latest last use, and combine moves that register's zero into the test, next to the branch.
- 70 -> 10: `i = 0;` as a statement right after the quotient, the loop `for (; i < n; i++)`.
- 10 -> 0: the member read through a pointer member goes through one local set twice, `p = o->tex; p = ((Tex *) p)->data;
  G = p;` (decomp-repair rule `pointer_member_chain_one_local`, PR RetroReversing/decomp-repair#5540).

Failed experiments that would otherwise be repeated:

Every order of the two zeros, the quotient, the packet and the `do { } while (0)` before the loop, with one accumulator
for both loops: 20 at best (the zeros in each other's place). The accumulator as `i * step`: 700 or more. An `if (n != 0)`
guard with a `do .. while` body puts both zeros right but drops the test's dead pseudo, so the frame is 8 bytes short
(665). Without the `do { } while (0)` before the loop the division sinks below the packet's loads (420).

What is controlled evidence and what is one function:

The cse and combine rules are read in the compiler source and in this function's dumps; each score is the exact judge's
on this one function. Which variable the game reused after the last loop is not known: any later use gives the same code.
