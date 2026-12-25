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
table. First left at 610 with a single kind of difference, then **matched (0)**: see "The match" below. The target computes the switch's setup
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

The match (610 to 0, no other change):

- `cc -K` keeps `as1`'s input (`t.G`, 16-byte records), and `as1` runs on an edited copy. Adding `move $3, $0; bne $3, 0, L` and
  labels by hand at every block boundary of the chain showed which edges give the target's order: a dead back edge from the
  fourth arm's start to the third compare, and with it any dead edge into the third arm, its own start included. No other
  pair did. Neither branch leaves an instruction.
- In C each edge is a loop whose test is a constant uopt doesn't fold: `do { if (ret) break; ... } while (ret ? 0 : 0);`, with
  `s32 ret = 0;` above. One goes round the third and fourth compares (the third arm leaves with `goto`), one is empty at the
  third arm's start. A `?:` value takes a frame word like a local.
- `if (ret) break;`, which uopt drops later, is what makes it work: without it uopt sees an invariant loop, loads `self->id`
  above it in another register and moves the zero out, and `as1` then keeps the branch. That left 7 words, `$v0`/`$v1`
  exchanged for the hit id.
- One more use of the hit id that is dropped too, `while (ret && self->hitId) {}` in either loop, turns those two round: 0.

What is controlled evidence and what is one function:

The scores are controlled edits of one source; the rule about `as1` is inferred from its output on this one function, not
read from a listing. The two edges are what the target's order needs; the C that gives them here is invented scaffolding, and
what the original wrote there is not known.
