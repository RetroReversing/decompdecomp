---
title: G.x + a * f(..) with G address in a saved register before the call is an inline accessor, not a pointer local
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 283-instruction N64 camera update with three modes. `out.x = G.pos.x + dist * cosf(angle);` in
two of them. The target forms G's address before the call (`lui $v0, %hi(G)`, then `addiu $s1, $v0, %lo(G)` in the `jal`'s
delay slot) and reads `0x24($s1)` after it. In one mode the address is formed a second time after a test with a branch inside it; in the
other, whose test is straight-line, `$s1` is used to the end.

The source change, and the measured result (isolated judge, then the app's match): with
`static inline Player *player(void) { return &G; }` and `player()->pos.x` at each read, 0; with everything else exact:

| the reads | score |
|---|---|
| `player()->pos.x` | 0 |
| `G.pos.x` | 3475 |
| one `Player *p = &G;` for the function | 7060 |
| `p = &G;` at the head of each mode | 5885 |
| a statement expression, `({ T *p = &G; p; })->pos.x` | 3475 |

Why: the call to the accessor leaves the address in a register that is set where the operand is expanded, before the other operand's call. A
plain `G.pos.x` stays a memory operand and its address is formed after the call. Each accessor call makes an address of its own, which cse joins
only as far as it follows the code: past a straight-line `if`, not past one with another branch in it. So an address formed again after such a
test, though it still sits in a saved register, points at the accessor and away from a pointer local.

In the third mode, where no call follows, the plain `G.pos.x` is right (the accessor there gave 2906 against 1586). There the
target reaches the record from its own matrix, `addiu $v0, $v0, -0x34`: the matrix is a member of the same record, not a global of its own.

A second lesson from the same function: `v.x = T[I].x; v.y = ..; v.z = ..;` with the table a pointer global and the target's `lui %hi(T)` before
`lui %hi(I)` is a block's own `T *t = T;` and `t[I].x` (470 -> 0); a pointer to the row changes nothing.

What is controlled evidence and what is one function: the table is one function's exact source with one thing changed. The explanation is read
from the results, not traced in SN's build.

Library: decomp-repair rule `table_row_vector_copy_table_local` for the second lesson; the accessor is on the repair list.
