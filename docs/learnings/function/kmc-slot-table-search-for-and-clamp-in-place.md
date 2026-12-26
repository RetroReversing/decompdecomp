---
title: Two halfword searches of a slot table: plain for loops, a u16 parameter and a member clamped in place
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: two neighbours of one N64 file (func_80041CB8, 92
instructions; func_80041AFC, 111), KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. Each finds a slot of a 16-byte record table by a
halfword key with a loop, works on it only when the index is below the count and not zero, then searches the table again for
another key. The target masks the counter with `andi 0xFFFF` at every use.

The source change, and the measured result before and after (scores, the judge used), all by the app's judge:

- func_80041CB8, saved best 695: `for (i = 0; i < N; i++) if (T[i].id == arg0) break;` with no early `if (N == 0) return;`
  before it, `u16 arg0` and no copy of it, one `u16` counter for both searches, one argument to the callee, and the member
  itself stepped and clamped (`T[i].val += arg1; if (T[i].val >= 100) .. else if (T[i].val < 0) ..`): 0. The member form
  stores first and extends afterwards (`addu; sh; sll 16; sra 16; slti`); a local `val` extends before the store.
- The guard is two nested tests, `if (i < N) if (i != 0) {`: `i < N && i != 0` is folded into `sltu; sltu; and; beqz` (505
  where the nested form is 85, the rest the same).
- func_80041AFC, m2c draft 2426: the same loops, and `memcpy`-style arguments as `&R[i], &R[i + 1]` on 16-byte records
  (byte sums `&B[(i + 1) * 16]`: 275): 0.

The library now does both: decomp-repair rules `stored_sum_local_clamp_in_place` and `entry_bound_return_into_for_init` (225 -> 100
-> 0 after the existing families), `m2c_halfword_search_goto_u16_for` (2426 -> 641, then `typed_record_loops` 10, `flag_temp_inline` 0).

Failed experiments that would otherwise be repeated: a counter of its own for the second search leaves register rows only (85);
`if (i >= N || i == 0) return;` 795; a word parameter copied to a `u16` local 640 and up.

What is controlled evidence and what is one function: each edit was undone alone on the exact source of func_80041CB8 (85, 100,
185, 285, 370; the `s0` copy of the member changes nothing). The nested-test row is one function.
