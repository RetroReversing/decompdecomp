---
title: Thumb arms that differ in one loaded argument and share their calls were two whole arms in the source (GCC 3.0)
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 188-instruction packet loop: poll, receive, check three
signature bytes, a `switch` with a jump table. Its default arm is `cmp r1, #0x28; bhi B; ldr r0, =A; b JOIN; B: ldr r0, =B;
JOIN: adds r2, r5, #0; bl log; bl reply; b TOP`.

The rule: GCC 3.0 places blocks (`bb-reorder.c`) before its second jump pass merges equal tails. In `make_reorder_chain_1` a
block's only unplaced successor comes straight after it, so arms that already share a join (`c ? A : B`, or a local set in
both) come out as `bhi B; ldr A; JOIN: ..; b TOP; B: ldr B; b JOIN`. The target's order, with the second load between, needs
two arms that both hold the calls to the end: they are placed one after the other and merged afterwards.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for the last):

| default arm | score |
| --- | --- |
| `log(c <= 0x28 ? A : B, c, v); reply();`, or a local set in both arms | 440 |
| the call in both arms, `reply();` once after them | 1570 |
| both calls in both arms, `<=` first | 200 |
| both calls in both arms, `>` first | 0 |

Two more places where the written order of arms decides, from the same game:

- The loop's wait (`cmp r0, #0; bne WORK; bl wait; b TOP; WORK:`) needs the work written first: `if (ready()) { WORK } else {
  wait(); }`. `if (!ready()) { wait(); }`, with `else` or `continue`, puts the wait at the function's end (1900 against 440).
  `x == 0` is guessed false, so the arm it guards is moved away.
- `y = row == 0 ? 0x2F : 0x58;` against `row != 0 ? 0x58 : 0x2F` (a 140-instruction icon grid): the same instructions and
  layout, but the reload registers of the two constants (`movs r2, #0x58; mov r8, r2`) are exchanged (0 against 20).

A record's three signature bytes tested as `p->magic[0] != 'C' || ..` are read as one word and masked; as `u8 *p`, `p[0] != 'C' ||
..`, byte by byte, as in the target.

Failed experiments that would otherwise be repeated: 56 combinations of loop form (`while (1)`, `do`, `goto`), order of the
ready test and of the signature test, and four default arms without the second call in them: none below 440. The loop's form
changes nothing.

What is controlled evidence and what is one function: each table is one function, one edit at a time. The placement was read in
the compiler's source, not traced. decomp-repair: `ternary_call_tail_into_arms` runs for ARM since #5924 (440 -> 200), then
`branch_orientation` gives 0; `ternary_result_branches` already made the 20 -> 0 step.
