---
title: IDO 5.3 -O2, a written `!= 0` or `== 0` anywhere before a block copy takes one temporary from the copy
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 131-instruction boss initialiser of an N64 game: two 7-word record copies into the frame (`lw $at, 0($t0); sw $at; lw $t3,
4($t0)`), one in each arm of `if (*(u8 *)((s8 *)p + 0x28) != 0)`, after a guard `if (*(u8 *)((s8 *)p + 0x28) == 0)`. The `$at`
copies name IDO 5.3 (225 under ido-7.1, 165 under ido-5.3 with the same C). What was left were `$tN` rows only: the target
skips two temporaries between the copy's source address and its load register (`$t0`, then `$t3`), ours one (`$t2`), and
everything after is one register round.

**Fix:** the tests are plain truth tests, `if (!*(u8 *)((s8 *)p + 0x28))` and `if (*(u8 *)((s8 *)p + 0x28))`: 165 -> 0. Either one
alone is still 165, because one written compare before the copy is enough. The -O1 case is
finding/ido53-zero-compare-shifts-struct-copy-temporary.md. decomp-repair `truth_test_zero_compare_drop` takes a field read
through a cast since #5577 (its combined child is the 0; the one-test children stay at 165).

How it was isolated (`cc -S` on a function of a few lines, then the judge): ugen writes one `.set noat` before the copy and
skips two temporaries, or two `.set noat` and skips one.

- No test before the copy, or `if (byte)` with the byte loaded from memory: two skipped. `if (byte == 0)`, `if (byte == b)`: one.
- A test on a parameter still in its argument register (`if (a)`) also gives one, and so do stores through a pointer.
- A store to a global (`G = 1;`) between the test and the copy gives two again; a call mostly doesn't.
- uopt's output for the two copies in one function is word for word the same, so ugen decides it, not uopt. Which
  of its inputs it reads is not known (no source for it).

**What did nothing** (all 165, or worse): the copy as an array, a record, an initialiser, through pointers to either side, in a
comma expression or a block of its own; prototypes of the calls beside it; statements on one line; functions in front.
`curve[G & 0xFF]` gave 85 by taking the missing temporary one step too late, which is a coincidence and not the source. The
callee before the copy must be `void`, though: `s32 setObjectAngle()` moves the frame address from `$v0` to `$v1` (215).
