---
title: A switch arm's break guard and a byte element updated through its own pointer decide the registers (IDO -O2)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 menu cursor updater for two players (352 instructions, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul`). The stick is turned into a direction by float thresholds, then each player has a `switch` with a
jump table of five entries: two arms move a cursor that wraps round, two change a byte in a table (`lbu; bnel; lbu` from
one address, `move $v0, $v1` before a `div`). The C is exact under both `ido-7.1` and `ido-5.3`; C++ (`-ncc`) tests the
five labels with `beq`, so the jump tables rule it out.

The source change, and the measured result before and after (scores, the judge used):

The app's saved best was 6539 after 36 attempts. Written by hand from the target with a typed record and float literals,
the first compile was 6395. Exact in the app. Isolated judge, each on top of the one before:

- The flag set before the store it goes with: 6395 -> 6175.
- The wrapped cursor's new value in an `s32` local, `next = (idx == p->first) ? p->last : idx - 1; p->cursor = next;`:
  6175 -> 3490. A `u8` local gives an `andi` (4705); a cast or no local puts the store in both arms.
- `value = &p->choices[idx]; *value -= 1;` where the test before it reads `p->choices[idx]`: 3490 -> 170. Through one
  expression, or one pointer for the test and the update, IDO keeps the first `lbu` and the target's second is missing.
- The cursor in a `u8` local in every arm, not read as the member: 170 -> 70.
- The two table arms of the first player as guards, `if (p->counts[idx] == 0) { break; }`, not `if (p->counts[idx] != 0) {
  .. }`: 70 -> 0. The instructions are the same; only `$a1` and `$a3` were exchanged, between the count less one and the
  switched member.

Failed experiments that would otherwise be repeated:

- For the last 70, about 90 spellings of locals for the count, the count less one and the switched member, their types
  and order, `default:` and the place of `case 3:`: 70 or worse. One local for the count less one shared by both players moved the
  switched member to `$a3` but took `$a0` from the count (130).
- `volatile` on the byte table gives the second `lbu` too, but not the `move` (870). It was not needed.
- The record's pairs as two-element arrays: 90 against 70, the `bne` operands of the cursor test exchanged.
- No `case 3: break;`: the compiler writes no table for four labels (5645 against 985 with it).

What is controlled evidence and what is one function:

One function's match; the numbers are controlled for it only. No scaffolding. decomp-repair PR 5846 has eight rules that take
m2c's draft 12561 -> 0 with no hand step. The one for neighbouring jump tables, where m2c gives the first `switch` the
second one's entries as `case 6: goto switch_1_6;`, also improved two other drafts (25911 -> 20640, 14834 -> 10884).
