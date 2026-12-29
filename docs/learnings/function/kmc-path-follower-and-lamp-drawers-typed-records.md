---
title: Seven path-follower and lamp-drawer functions written once from the target, and their last edits (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Seven functions of 140 to 298 instructions of a racing game, saved at 790 to 10340: four of a computer driver's path (a list
of legs, `{ index, node, dist, width }`, in the driver's record) and three drawers (a ribbon, lamp sprites, lamp glow).
Each was written once from the target with typed records.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, confirmed by `compile_and_diff`:
- Target speed (1920 -> 835 -> 0): the game's globals as members of the one state record. As plain externs, a store through
  the driver's pointer sinks past their loads into a branch slot, and a word read twice isn't kept by address.
- Brake look-ahead (1065 -> 910 -> 0): the loop's bound written in the `for` test (`i < p->count - 1`), not in a local, gives
  `addiu $v0; blez $v0; addu $a1, $v0, $zero`; a maximum stored to a word is one ternary under the conversion.
- Leg list (790; 1220 at the first compile -> 0): `p->count = 0;` stands before another store through `p`, so the entry test loads it again.
- Driving update (9397; 215 -> 0): the switched flags are unsigned, and each difference has a float local of its own.
- Ribbon (8181; 8345 -> 1630 -> 655 -> 20 -> 0): the callee's second argument (`&cursor`, a dead-looking `lui $a1; addiu`), a
  local for the camera's slot, and the SDK's `(v * 2) & 0xFF` packet words. Those masks are deleted later, but they make the
  outer loop too long for loop.c to move a command word out of it (`lui; ori` stays inside). Last, the spent vertex cursor is set
  to each quad's first vertex, so it outlives the block's base and keeps its register.
- Lamp sprites (10340; one constant wrong, then 0): nested rows (`G.slots[i].lamps.pos[n]`) and one packet macro.
- Lamp glow (3908; 700 -> 75 -> 0): docs/learnings/finding/kmc-equal-call-arms-weigh-in-register-allocation.md.

decomp-repair rules `for_member_start_before_prior_stores`, `indexed_element_tests_through_spent_cursor` and
`two_way_call_choice_as_three_way_like_siblings` make the edits the library lacked; the other last edits it already finds.

Failed experiments that would otherwise be repeated:

- Leg list: the counter's zero in the `for` header, after the other stores: the entry test compares a constant zero (1220).
  The zero early but the node's index read before the last store: the driver's car pointer is loaded in another order.
- Ribbon: ten orders of `v = E; base = v;` around the counter's step and the first packet: 2 rows at best, never 0, until the
  second loop used the cursor. The second loop walking the cursor (`v += 2`) gives `-0x30($a2)` offsets.

What is controlled evidence and what is one function:

The last edits are controlled within each function. The reason for the hoisted command word is read from the loop dump
(119 instructions, the constant moved) and from the exact source; the threshold itself was not traced.
