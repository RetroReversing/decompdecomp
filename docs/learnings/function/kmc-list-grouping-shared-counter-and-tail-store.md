---
title: A sorted list cut into groups: one counter and one key for both loops, the tail store in both arms
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 116-instruction N64 function that counts a linked list,
sorts an entry array, counts the runs of equal keys in one loop and fills one group record a run in a second. The saved best was
30: six register rows, the first loop's counter in `$a0` where the target has `$a3` although `$a0` and `$a1` are free there.

The rule: a caller-saved register skipped while lower ones are free says the variable also lives where those are taken. The two
loops share one counter (and one key), and the second loop's reduced pointers hold `$a0` and `$a1`.

The source change, and the measured result before and after (scores, the judge used): a rewrite with typed records and
`for (i = 1; i < count; i++)` subscripts, judged with the app's judge, 470; then
- `if (groups < count) for (i = 1; ...)`: 365. Both hold 1 there; cse tests the entry on the equal register that lives longest, so a
  shared counter takes a test the target makes on the other local (`slt $v0, $s0, $s1; beqz $v0; addiu $a3, $zero, 1`).
- the loop's last statement `t->g[n].end = &e[i + 1];` written in both arms of the `if` before it: 75. The compiler merges the
  stores again, but the reduced offset has 9 references instead of 7 by then and is allocated before the counter.
- the key's assignment in the first loop in a `do { } while (0)`: 0. It weighs one reference more, which puts the key
  (13 references over 38 instructions, priority 1.026) before the counter (15 over 41, 1.098). This fence is scaffolding.

decomp-repair #6332: `counted_for_guard_by_equal_local`, `loop_tail_store_in_both_arms`; then the existing `loop_ref_weight_fence`.

Failed experiments that would otherwise be repeated: the group's three stores in any other order in either place (135 to 1610),
`i = groups` as the loop's start (470), the run count as an inline function (1085), separate counters (90 at best).

What is controlled evidence and what is one function: each step was judged alone and in order on this one function; the reference
counts are from the compiler's own allocation dump. The cse reason is read from the output, not traced (hypothesis).
