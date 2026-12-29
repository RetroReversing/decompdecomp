---
title: Two arms that end up as one block: write both out, a goto gives other delay slots (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What it looked like: a 139-instruction N64 script store. `beq $v1, $a0, ARM+4; move $a0, $s1; j END; li $v0, 3` in the target, where a `goto` to the
shared arm gives `beq $v1, $a0, ARM; li $v0, 3; j END; nop`. Three rows, all delay slots.

The source change: no gotos. An `if`/`else if` chain on the type, its last `else` a `switch` with the conversion case, the string case and
`default: return 3;` in that order; the plain store and the string arm are each written out twice. Cross-jumping merges the copies: 0.

Failed: the store alone written twice (right slot, but the store is not merged: 4 extra instructions); `default` before the string case 600; the outer
chain as a `switch` 5155 and 1625; every form with a `goto` to the arm.

The saved best (375) scored better than the honest program because it had lost `if (r != 0) return r;` after one call; putting it back
gave 1360. Check a low best's meaning before tuning it.

Why the slot changes is a hypothesis: reorg uses block liveness from before the copies were merged and finds $v0 live at the arm. One function.
