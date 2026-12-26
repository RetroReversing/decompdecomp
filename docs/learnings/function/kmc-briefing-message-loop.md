---
title: A briefing-message loop: goto loop, a case -1 beside default, nested guard, an index shared between arms
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 308-instruction N64 briefing-message loop (a message shown, a button waited for, the
next one chosen from two record tables), its saved best m2c's untouched draft at 7719.

The source change: written once from the target with typed records, then four edits (isolated judge, then the app:
matched, 0). In the order they were made:

| source | score |
|---|---|
| typed, the loop as `while`, the pick as a `switch` | 12771 |
| the loop as `loop: .. goto loop;`, the pick as separate `if`s | 680 |
| the pick as a `switch` with `case -1:` beside `default:` | 0 |

- The loop's arms return. As a `while`, loop.c moves those arms out of the loop and hoists the row's offset; as a `goto`
  loop there is no loop for it to work on and the blocks stay where the target has them.
- A `blez` right after the `beqz` of a tree that picks a value is a case below zero that shares the default's arm:
  `switch (g) { case 0: k = n * 2; break; case 1: k = n * 2 + 1; break; case -1: default: k = -1; break; }`. Without the
  `case -1:` 355; with an arm of its own for it 225.

With only one thing left in m2c's form in the finished source:

| left as m2c had it | score |
|---|---|
| the second table's index inside the subscript, `T[(n * 2) + 1]`, below the test | 1485 |
| one call's three arguments in locals set in two arms, the flag set in both arms | 1355 |
| `if (f()) { .. return x; } return 0;`, not `if (!f()) { return 0; }` first | 1165 |
| a temporary for the counter's next value | 795 |
| the pick as `(a != 0) && (k = -1, ..)` | 680 |

- GCC distributes the constant of `T[(n * 2) + 1]` into the address. The target has the sum in a register before the
  test, so the source set a local there. A local of its own gives 240; the local the other arm uses for its index gives 0.
- m2c's `t + &D` with `extern M2C_UNK D;` is a wrong program: `D` is a word there, so the byte offset is scaled by four
  again.

From the untouched draft, decomp-repair #7121's rules with edits the library already had reach 0 in 16 steps
(7719 -> 6925 -> 6375 -> 4730 -> 4165 -> 4145 -> 5562 -> 3902 -> 3127 -> 2507 -> 2242 -> 1662 -> 340 -> 310 -> 0, two
of them not changing the score). They were applied in an order chosen by hand. One step scores worse where it stands: a flag
set once after an `if` instead of in both arms (4145 -> 5562). Moved to the end it gives 1130 -> 0, but then typing the
pointer column goes 400 -> 1470 before it, so a search that keeps only improvements stops on either order.

Failed on the last swapped pair of the byte-offset form (60: a `sll` and a `lw` in the wrong order): the load first 120
or 140, the index in a local 450, the offsets set in the other order 650. The records typed as
`D[n].rows[i]`, with no offset locals, gave 0.
