---
title: retry loop as do-while so every exit shares one bottom test (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 176-instruction retry prompt in an N64 game, sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`. The saved best was a `for (;;)` with `if (flag == 1) { continue; } return x;` written at two places. The
target has one bottom test (`beql`) that both paths reach, and clears a one-shot flag in the slot of the branch that
tests it.

The source change, and the measured result before and after (scores, the judge used):

- `do { ...; continue; ... } while (flag == 1); return x;` in place of the `for (;;)` with two copies of the test.
- `fp = 0;` at the head of the `fp != 0` arm, and the `== 0` arm written first.
- The zero store after the test's call: in both of the first two arms of the `else if` chain, or after a result local.
- A wait loop's `done = 1;` inside the button test it belongs to. The saved best had it ahead of the test, which
  scored lower but left the loop on any button.

Saved best 691, app judge 0. The four decomp-repair rules `retry_loop_do_while_flag_reset`,
`zero_store_before_else_if_into_arms`, `wait_loop_done_flag_into_its_test` and `branch_orientation` reach 0 from the
saved best with `prove_chain.py --combine 10`.

Failed experiments that would otherwise be repeated:

From the faithful form of the best (731): the loop shape alone 1697, the flag reset alone 1315, both 820. The library
before these rules stopped at 691.

What is controlled evidence and what is one function:

One function.
