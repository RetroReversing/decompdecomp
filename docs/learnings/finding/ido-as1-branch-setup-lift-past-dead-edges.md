---
title: IDO -O2 - as1 lifts a switch's setup past the compares above it when a dead loop or a dead entry surrounds them, and an empty test of a parameter orders the float registers
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An 804-instruction N64 damage handler (`func_802C0174` in `aero-fighters-assaul`, flags above; `ido-5.3` scores the same):
one hit id compared with five fields in an `if`/`else if` chain, the fourth arm a `switch` on a parameter with a jump
table. **Not matched**: best 517, and 610 with a single kind of difference left. The target computes the switch's setup
(`addiu $t2, $a3, -1; sltiu $at, $t2, 8`, and `sll $t2, $t2, 2` in the slot of the `bne`) in the block of the *second*
compare, two compares above the switch's own, and leaves the load stalls of the third and fourth compares unfilled, though
the third arm's `move $a0, $s0` could fill one.

The source change, and the measured result before and after (scores of `fast_judge.py`):

- Typed records, one block of locals an arm: **705**. Only register and order rows.
- `if (level) {}` (a float parameter) before the chain, or `if (part) {}` (the switch's parameter) first in the switch's
  arm: **610**. It writes no instruction and exchanges `$f12` and `$f14` for the two float parameters everywhere. Every
  row but the setup's place is then right.
- Two tests that are always false but survive to the assembler, `if ((part * 0) != 0) goto L;`, between the second and
  third compares, one into the third arm and one to the fourth compare: **517**. The third arm's `move $a0, $s0` then stays in
  the `jal`'s slot as in the target. The lower score is not a better source: each pair of these tests takes two frame
  words *below* the locals, so every local is 8 bytes off. Start from the 610 one.
- A loop round the third compare to the end of the chain, `do { if (hit ? 0 : 0) break; ... } while (level ? 0 : 0);`,
  every arm leaving with `goto`: **860**. The setup is in the second compare's block as in the target, but
  `move $a0, $s0` is lifted there too and the last arm gets a `b` and a `nop`.

How `as1` seems to decide it (read from about 25,000 small variants, `cc -S` beside the object):

- It fills a block's load stall from a block it dominates, one step up the dominator tree: the switch's setup reaches the
  fourth compare in a plain chain, no higher.
- Inside a loop the arms that leave don't count, and what doesn't change in the loop goes up to the block before it, over
  several compares, a call's `move $a0, $s0` with it.
- It works this out before it drops branches it knows are never taken (`move $3, $0; bne $3, 0, $L`), so a branch that
  leaves no instruction still changes the order. The branch is dropped only when the zero is set just above it: a flag
  set before the loop stays as a `beql`.
- `(x) ? 0 : 0` survives as a `while` test, not as a forward `if`; `(x * 0) != 0` survives as a forward `if` when the zero
  is used twice, and is folded when it is used once.
- A second entry into an arm from outside the loop stops the lift out of that arm.

Failed experiments that would otherwise be repeated:

- `ido-7.1-ncc` and `ido-5.3-ncc`: 3889. The virtual calls look like C++, but NCC never writes a jump table
  (`ido71-ncc-switch-source-order-beq-chain.md`), and the target has one.
- No effect on the setup's place: other forms of the `||` and the `else if`s (`goto`, early `break`, nested), `volatile`, self and
  unsigned-with-zero comparisons, uninitialised locals tested empty, no-op statements between the arms, every compiler flag.
- The dead loop and the dead entries together, with the back edge at the chain's end, in the switch's default, before the
  fifth compare or in the fourth arm: the setup or the `move` is right, never both. So is an entry from the
  first arm's end (it costs instructions). A one-minute evolutionary search over all these positions found nothing below them.

What is controlled evidence and what is one function:

The scores are controlled edits of one source; the rule about `as1` is inferred from its output on this one function, not
read from a listing. What the original had there is not known: something that puts the second to fourth compares under one
dead branch or loop, with no frame word of its own.
