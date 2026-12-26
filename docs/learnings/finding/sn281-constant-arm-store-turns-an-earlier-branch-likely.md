---
title: GCC 2.8.1: an if/else of two constants far below decides whether an earlier branch is `bnel` or `bne`
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 474-instruction N64 event handler. One row was left, `bnel $v1, $v0, L` where the target
has `bne`, with `addiu $v0` in the slot. The cause stood about 300 instructions below, on the way the branch falls
through: `if (!r) { x = 0xD4; } else { x = 0xD3; }`.

Why: jump.c turns two arms that store one constant each into `x = B; if (c) x = A;`. reorg.c then moves the load of B
(`addiu $v0`) into that branch's slot, and `update_block` leaves a `(use (insn))` where it was. `mark_target_live_regs`
follows the path from the earlier branch, meets that USE, and takes $v0 as needed there. The earlier branch may then only
fill its slot from the target by annulling, so it becomes a likely branch. Seen by tracing `mark_target_live_regs` in the
native 2.8.1 build under lldb: the USE of the `li $v0` was the insn that set the bit.

The source change: `if (!r) { if (s) x = 0xD4; else x = 0xD4; } else { x = 0xD3; }`. The jump pass no longer sees the
pair, and the arms are merged later at no cost. 200 -> 0 (the app's judge). decomp-repair:
`constant_store_arm_identical_guard`. The guard is scaffolding; the original source of that arm is not known.

It works in the other direction too: when the target has the `bnel`, something on the fallthrough path must put a load
of the same register in a later slot. In a 99-instruction dialog opener `v = id; if (!k) v = e->id;` did it
(`bnez; move $a1, $s7`), where `if (k) v = id; else v = e->id;` left a `bnez` in place of the `bnel`.

Failed experiments: grids of `do { } while (0)` fences round the branch itself never made it plain without breaking
other rows (15 at best). Look below the branch, not at it.

What is controlled: the arm's guard alone moves the score between 200 and 0. The second function is one case.
