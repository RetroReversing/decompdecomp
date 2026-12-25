---
title: A nop left in a branch's delay slot before an else arm means the arm has a second predecessor; in C, a zero test IDO folds only late gives it
kind: finding
compiler: ido-7.1 or ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (ido-7.1 with -woff 649,838,712)
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 546-instruction N64 vehicle camera update with a 13-entry `switch` after a nested `if`. Everything matched except one delay slot:

```
target                          ours
bne  $a3, $at, else             bne  $a3, $at, else
nop                             lui  $a0, %hi(G)
b    join                       b    join
...                             ...
else:                           else:
lui  $a0, %hi(G)                lw   $a0, %lo(G)($a0)
```

as1 moves the first instruction of the branch's target into the slot. Edits of ugen's assembly show when it does not: when the `else`
label has a second predecessor of any kind (an unreachable `b else` is enough), or when `$a0` is live on the other path. as1's
cross-block limit ([ido-as1-cross-block-hoist-limit](ido-as1-cross-block-hoist-limit.md)) has no effect on this case.

The source change, and the measured result before and after (scores, the judge used):

```c
if (view == 10 || view == 12) {                                         /* 170 */
if ((view == 10 || view == 12) && !(view * 0) && !(view * 0)) {         /* 0 */
```

Isolated judge, 0 under both compilers; the app then recorded the match under the function's own profile (ido-7.1). uopt gives the
two equal tests one value and folds it to zero late, so ugen writes `move $v0, $zero; beq $v0, $zero, L`, which as1 turns into a plain
`b` while it still counts the edge to `else`. No instruction is left of it.

This is scaffolding, not the game's source: nobody wrote `!(view * 0)`. What the source had there is unknown. Try it only when
that `nop` is the last difference, and say so in the function's note.

These spellings gave the same code in a local compile: `(view + 1) * 0`, `view % 1`, `(u8) (view * 0)`, `view * 0 != 0`, a byte
local or a member times 0, and two nested `if (!(..))`.

The way there from m2c's draft (rules in decomp-repair #5859; differing instructions of a local compile, 285 at the start):

- One vtable local for the virtual calls in several cases, and tables read in place for the others.
- `t = f(a); o = g(a); d = t - o; x = K - 0.25f * d;` instead of one expression: 237 -> 187.
- `x = 0.0174533f; x *= m * 20.0f;` to keep the constant the first operand: 180 -> 172.
- `(f32) 1.0` for a multiplication by one that stays in the code: 253 -> 237.
- Pointers m2c typed `s32` declared as pointers, which moves the loads round a virtual call: 12 -> 3.
- Three unread bytes above the flag byte at 0xF4, which put it at the word's first address: 10 -> 3.

Failed experiments that would otherwise be repeated:

- One `!(view * 0)` only: folded early, no effect. The same for `& 0`, constant locals tested, comma constants, 64-bit constants and
  tests of an address.
- Several thousand clean forms: `switch`, `goto` and loop shapes, a separate selector variable, empty nests, other spellings of the
  virtual calls, `volatile` (56 rows differ), and 7,500 random wrappers.
- cfe, uopt, ugen and as1 of 5.3 and 7.1 mixed: always the same rows.
- as1's cross-block limit set from 9 to 30 in a private copy: no change here.
- The jump table moved after the function in ugen's assembly: the `nop` appears, but two later `bne` become `bnel`.

The Linux-only builds were not run.

What is controlled evidence and what is one function:

Controlled: the predecessor and liveness rule, by edits of ugen's output, and the list of spellings. One function: the match and the
steps from the draft. Not tested: other functions with a `nop` in this place.
