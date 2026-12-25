---
title: "GCC 2.96 puts a reload copy before a set that ends its arm; GCC 3.0 does not, so no statement order closes it (GBA)"
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 310-instruction Thumb block sender (a five-case
`switch` for the size, a header packet, then a `for (;;)` that polls and runs a three-state protocol) in a game built by GCC 3.0
(gba-gcc-296-near-misses-are-gcc-30.md). Two arms end with `subs r4, #8` (the bytes left) before `mov r2, r9; str r2, [r3]` (a
constant kept in a high register, copied down for the store). 2.96 puts `mov r2, r9` first, and the shifted ends then merge
differently, which makes up most of the score.

The rule, read in cc1's dumps and both compilers' schedulers: GCC 3.0 gives every register set in a block that ends in a jump and a
barrier a true dependence on the jump, so the set has priority 2, like the copy that feeds the store, and the tie goes to the
earlier insn. In 2.96 `add_branch_dependences` gives it an anti dependence of cost 0: priority 1. The copy always has 2 and
always goes first. A set that nothing later in the arm reads therefore cannot win by moving its statement.

The source change, and the measured result before and after (scores, the isolated judge; the function is not matched):

| C | GCC 3.0 -O2 | 2.96 |
| --- | --- | --- |
| exits by `break` | 3945 | 4065 |
| exits by `goto end;`, the label right after the loop | 0 | 3140 |
| and an empty `do { } while (0);` at the end of the three arms | 0 | 0 |

The empty loops are filler: they were a test of the rule and were not submitted. The plain C is right and waits for a GCC 3.0
toolchain. What made it exact under 3.0:

- `goto end;` for `break;`: `expand_end_loop` rotates a loop when it finds a jump to the loop's own end label near the top;
- a byte pointer for the three tag tests: members of a `tag[]` array were merged into one word compare;
- the count of the loop in its own local, copied from the size just before the loop;
- `state = 0;` before the first store of the timeout.

Failed experiments that would otherwise be repeated (2.96, against 3140):

- a `switch` on the state: 6150 (5925 under 3.0). `continue;` at the end of the arms: 3140.
- the shared send lines as an inline function: 3200 through pointers to the locals, 3440 returning the count.
- the arm inside one `do { ... } while (0)`: no change, its jump comes before the loop note.
- about 60 flag sets (`-O1` with `-O2`'s passes, `-fno-gcse`, `-fno-regmove`, `-mno-sched-prolog`, `-fno-schedule-insns2`, `-mtune=`): none better.

What is controlled evidence and what is one function: the priorities were read in the dumps and the empty loops confirm them;
one function. Its copy at another address was not compiled.
