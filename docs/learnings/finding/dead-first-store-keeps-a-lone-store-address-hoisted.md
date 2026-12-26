---
title: A lone zero store whose address the target hoists out of the loop had a dead store of the same global before it
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 161-instruction N64 function that scans a level's zones in a loop, with a `switch` on the zone's
type. One arm only clears a global. The target keeps that global's address in a saved register, set before the loop
(`lui $s5, %hi(G)`, then `beql $v1, $v0, L; sw $zero, %lo(G)($s5)`), and rebuilds another arm's address in the
loop (`lui $t0, %hi(H)` in a branch's delay slot). Ours was the other way round: G's `lui` in place, H's in `$fp`.

The source change, and the measured result (isolated judge, then the app's match): `G = zone->id; G = 0;` for `G = 0;`,
955 -> 0. The rest of the function was a `while` loop with `zone++; i++;` as its last statements; the same steps in a
`for` header gave 1705.

Why: loop.c moves an invariant only when threshold * uses * life reaches the loop's instruction count, and the threshold falls with every
move. The loop dump gives G's `lui` "life 1, savings 1, not desirable" as the last of 20 candidates in a loop of 133 instructions. The first store
shares the address, so it has two uses and a longer life, and is moved. flow.c deletes the dead store afterwards. The saved
registers are then one short, H's address gets none, and reload builds it again in `$t0`: a `$t` register for an address in a
loop that has calls is the sign of an invariant that was hoisted and lost its register.

Failed experiments that would otherwise be repeated, all 955: `G = 0; G = 0;`, the store in one or two `do { } while (0)`, in both arms of a test,
through a pointer local, `G &= 0`, `G -= G`, `G = z->id & 0`, `G = z->type - 3`, a read of G before it. `G = 1; G = 0;` gives 1065: the constant is a
register of its own. A pointer set before the loop gives 1320.

What is controlled evidence and what is one function: one function. That the original stored this member first is a hypothesis; any value
already in a register would do. The hoisting counts are read from the dump; the deletion in flow.c is inferred from the result.

Library: decomp-repair rule `dead_member_store_before_zero_store`.
