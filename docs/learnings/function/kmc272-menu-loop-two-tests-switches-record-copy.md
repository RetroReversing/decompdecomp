---
title: A menu message loop: two exit tests, two switches with merged stores, a six-byte record copy
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 226-instruction N64 menu message loop. Signs in the target: `beq; slti 2; beql` ladders whose `beql` slots hold a constant, all
reaching one `sw`; a loop entered by a jump to `bnez; nop; ..; bgtz` at its end; `lwl; lwr; lh; swl; swr; sh` between two globals.

Steps from the saved best (m2c's draft, 2855 after many attempts on its dispatch), app's judge:

| edit | score |
|---|---|
| `loop: if (A) { body: ..; goto loop; } if (B) goto body;` as `while (A \|\| B)` | 2065 |
| the message `if` tree as a `switch`, each arm with its own store (`G--`, `G += 3`) | 605 |
| the argument's `if` tree as a `switch`, each arm `v = K; G = v;` | 205 |
| the word and halfword copy as one assignment of globals of one record type | 0 |

decomp-repair rules `goto_loop_two_exit_tests_as_while_or`, `m2c_pivot_ladder_shared_store_switch`,
`m2c_pivot_dispatch_shared_store_switch`, `split_word_halfword_copy_one_record_type`. The saved best was also a wrong program: m2c had
lost the `+ 3` of one arm at the label the two arms shared.

What failed: the record copy through a cast between two different record types stays at 40 (the two addresses load in the other
order). In a typed rewrite (185 at the first compile), one local for a call's result and for the next call's result gave
`move $a0, $v0` before the test; a local of its own for the second result gave 0.

One function; the four steps also improve in every other order that was tried.
