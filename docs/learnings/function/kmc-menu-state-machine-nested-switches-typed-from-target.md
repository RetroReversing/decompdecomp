---
title: A 1087-instruction menu state machine of nested switches, typed from the target (108217 -> 12510 -> 420 -> 60 -> 0, KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: an N64 menu's event handler, `switch (state)`
with a `switch (event)` in every state: seven jump tables, compare trees, controller pak calls, the same two calls to a
sound function at the end of nearly every arm, and no saved attempt worth keeping. Flags as above, the project's own.

The source change, and the measured result before and after (scores from the app's judge, isolated and then recorded):
written once from the target with a plain `switch` for every table and tree, each arm with its own copy of the calls
(jump2 merges them): 12510 at the first full compile. Then, each measured by undoing it alone in the exact source:

- A `case -1:` label in front of a `default:`, 8560. `stmt.c` makes a jump table for at least 5 labels and a range of at most
  10 times their number (a grouped range counts twice): the table ran from -4 to 0x59, so it needed ten labels and nine
  were visible. Labels that go to the default leave no other trace. A second switch wanted the same (3560).
- `r = -1;` in the `else` arm of `if (f(..) == 0) { r = ..; } else { .. }`, not above the call, at both sites: 2680. The target has
  `addiu $s2, $zero, -1` in the slot of the call's own `bnez`.
- `else if (G != 0) { ret = 0; } else { f(); }`, not `G == 0` with the arms the other way round: 410.
- `default: break;` as the first arm of a switch with a two-label range and no other default: 360. The range's last test is
  `slti; beqz arm; j end` in the target and `slti; bnez end; j arm` without it.
- A case that falls into the next one, not a second copy of its body: 210.
- Two locals (`mins`, `hours`) used in two arms, declared in each arm's block, not at the function's top: 60, register rows only.
  At the top they are pseudos of two blocks, so global.c colours them after local-alloc has given `$a3` to a product.

Reading the tree: `case -4: break; case -3: break;` are two nodes, not one range (`group_case_nodes` compares the instruction after
each label), so the node a tree starts from tells how many labels there are, the empty ones included.

Failed experiments that would otherwise be repeated: seven spellings of the minutes and hours (`%`, `-= h * 60`, `buf[1] /= 60`, one
expression) gave 60 to 1660 while the locals were the function's; five of the six tried in the arms' blocks gave 0.

What is controlled evidence and what is one function: each score above is one edit undone. The rules are decomp-repair #6708
(`switch_leading_empty_default`, `case_arm_falls_into_equal_next_arm`, `call_test_default_into_else_arm`,
`else_if_zero_test_arms_flipped`); the last step is `case_temporary_nested_split`, and the missing label is
`default_neighbour_case`, which does not read negative labels or a switch that holds another one yet (on the repair list). The
threshold and the grouping were read in the compiler's `stmt.c`; the allocation order is inferred from the result.
