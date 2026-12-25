---
title: known repair orders tried blindly on open functions do no better than the greedy chain; an order is worth following only when somebody names it for a reason
kind: experiment
compiler: gcc-2.7.2-kmc, sn-n64-281, ido-5.3 and ido-7.1, each function's own flags
evidence: observation
date: 2026-12-25
---

Some matches need library repairs in an order whose first steps score worse: the later family has no child until the
earlier one has made its shape. Followed in order through the worse steps (`prove_chain(in_order=true)`,
`prove_chain.py --in-order`: a beam of 3, at most 6 children of each source a family):

| start | families, in order | greedy chain | in order |
|---|---|---|---|
| a 67-instruction loop (570, KMC GCC 2.7.2 `-O2 -g`) | `tail_guard_literal_early_return`, `byte_cursor_step_counter_block`, `second_cursor_offset_from_first`, `loop_returns_joined_result`, `lockstep_pointer_fold` | 480 after 399 compiles | 970, 940, 940, 60, 0: 10 compiles |
| a 30-instruction record walk (20, KMC GCC 2.7.2 `-O2`), two reads swapped by hand first (still 20) | `expanded_field_record_view`, `m2c_value_temporaries_readback`, `lockstep_pointer_fold` | 20 after 401 compiles (from the C before the swap) | 20, 210, 0: 10 compiles |
| the same without the swap | the same | 20 | 20, 210, 450: nothing |
| a C++ geometry routine (19030, IDO 5.3 behind `ncc`) | twelve `cpp_*`, `m2c_*`, `sqrtf_*`, `ido_*` families and `float_literal_global` once | not run here | 10810 after 40 compiles, worse than the start for the first three steps; the other float literals still to write |

So should the app try such orders by itself? The three orders above (the record walk's without the swap, the C++ one
without the literals) were run on 96 open functions of 12 N64 games drawn at random (saved score up to 20,000), against
the greedy chain over the same families:

| | compiles | improved | per 1,000 compiles |
|---|---|---|---|
| three orders, blindly | 382 | 14 (12 functions) | 37 |
| greedy chain, the same families | 902 | 35 | 39 |

The best of the three orders ended lower than the greedy chain on 1 function and higher on 27. No better per compile, so nothing
in the app runs orders by itself. The table that would learn them from exact matches (`repair_sequences`) was empty in
the home measured, so there was no learnt order to test either.

What is one function: each row of the first table. What is a sample: the second table, one run each.
