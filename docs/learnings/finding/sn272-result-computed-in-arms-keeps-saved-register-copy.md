---
title: a result ending `mflo $s0; move $v0, $s0` was computed in each arm of the if/else, not after the join (SN GCC 2.7.2)
kind: finding
compiler: sn-n64-272-0001 -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An 87-instruction N64 fixed-point angle routine (SN GCC 2.7.2, `sn-n64-272-0001 -G0 -mips3 -O1 -mgas -meb
-mhard-float`): a two-arm `if`/`else` whose arms each end in a call, then a product and a division of the result
local, then `return p;`. The saved best had every instruction right except the end: the target has `mflo $s0` and a
`move $v0, $s0` before the epilogue's `lw $ra`, the candidate `mflo $v0` and no copy (1 register row, 1 missing row,
score 105). The target also reaches the shared tail with a `j` whose delay slot holds the first arm's last argument
(`addu $a0, $s0, $zero`), the mark of a tail the final jump pass merged.

The source change, and the measured result before and after (scores, the judge used):

The statements between the join and the `return` written at the end of each arm, the `return` left after the join:

```c
if (c) { ...; p = f(a); } else { ...; p = f(b); }      /* 105 */
p *= g(x - y);
p /= d;
return p;
```

```c
if (c) { ...; p = f(a); p *= g(x - y); p /= d; }       /* 0 */
else   { ...; p = f(b); p *= g(x - y); p /= d; }
return p;
```

105 -> 0 (`fast_judge`, then the app's judge recorded the match). The rule, read from the `-da` dumps of both
sources (the compiler's source is not public, so the pass names are GCC 2.7.2's): with the division and `return p;`
in one basic block, combine substitutes the division into the copy to the return register (`(set (reg v0) (reg p))`,
`p` dead after it), so the quotient is computed in `$v0`. With the join's label between them the copy is alone in its
block, combine has nothing to fold into it, the quotient stays in the local's saved register and the copy stays a
`move`. Cross-jumping after reload then merges the two arms' identical runs back to one, from the shared `jal` on.

Failed experiments that would otherwise be repeated:

Earlier attempts tried nine spellings of the tail after the join (another local for the result, the angle or the
divisor reused for it, `p = p * g() / d` in one statement): all compile to `mflo $v0`, because every one leaves the
last assignment and the copy in one block. Only the block boundary matters.

What is controlled evidence and what is one function:

One function, verified by the judge (exact bytes). The mechanism is read from that function's two dumps, not from a
separate controlled test. decomp-repair's JSON rule `returned_result_tail_into_arms` makes the edit where the target
copies a saved register to `$v0` right before restoring `$ra`; it gives the matching child from the saved best
(`decomprepair run rule:returned_result_tail_into_arms`, 105 -> 0), where `else_tail_into_arms`,
`block_tail_into_if_arms`, `branch_value_run_sink`, `call_into_each_arm` and `tail_statement_into_arms` made none.
