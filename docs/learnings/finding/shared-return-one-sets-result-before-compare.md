---
title: shared return one sets result before compare
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0001) -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 123-instruction N64 predicate: a `switch` on a mode byte whose arms test a `u16` id against ranges and return 0 or 1.
Its last arm ended `if (id != K) return 1; return (G == A || G == B) == 0;`. Every instruction was right, but in that
arm's last block the zero-extended id sat in `$v1` and the constant in `$v0` (`andi $v1, $a0, 0xffff; addiu $v0, $zero,
K; bnel $v1, $v0`), where the target has `andi $a0, $a0, 0xffff; addiu $v1, $zero, K; bne $a0, $v1` with the `andi`
copied into the slots of the `bnel`s that reach the block. One arm earlier, the last range test's slots were filled the
other way round too (`beqz` to the shared `return 0` with `addiu $v0, $zero, 1` in its slot, then `j; nop`).

The source change, and the measured result before and after (scores, the judge used):

The app's judge. `if (id == K) { if (G == A || G == B) return 0; } return 1;` in place of the two statements above:
1685 -> 0. The compiler's jump dump (`passes.py --save`, `.jump`) shows why: with one shared `return 1`, jump.c makes
the inner `if (..) return 0; return 1;` a store-flag (still `sltiu`, as before) and moves `$v0 = 1` above the outer
compare. `$v0` is then live through the compare's block, so local-alloc gives the block's own two values the next free
registers, `$v1` and `$a0` (the parameter dies there). In the old form `$v0 = 1` comes after the branch and the two
values take `$v0` and `$v1`. Reading it backwards: a compare block that skips `$v0` for its temporaries, with
`addiu $v0, $zero, 1` in the slot of its branch, had the result set before the test.

The earlier arm's slot rows went with it and needed no edit of their own: six spellings of that arm (plain returns,
a shared `goto` label, one `||` test, `else break`) were all 0 with the new last arm and all 1685 or worse without.

Failed experiments that would otherwise be repeated:

For the last arm: `return (id != K) ? 1 : (..) == 0;` 1745; `return id != K || !(..);` 3435; an inner `switch (id)`
1685; `if (id != K) return 1; else return ..;` 1685; `if (id == K) return ..; return 1;` 1685. `-O2` was worse (2335).
The library's families from the saved best stopped at 1565 (`prove_chain.py --families all`, 400 judged).

What is controlled evidence and what is one function:

One function; the order of `$v0 = 1` and the compare was read in the compiler's own dump for both sources, the
allocation reason is a reading of it. The permuter's form is the decomp-repair rule
`guard_return_one_negated_value_nested`.
