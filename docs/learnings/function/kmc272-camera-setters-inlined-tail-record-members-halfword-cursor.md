---
title: Four camera setters: an inlined neighbour's tail, one symbol per record member, a halfword cursor (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four functions of 120 to 178 instructions in one N64 camera file, matched from m2c's drafts (saved bests 3286, 5870, 5700, 7795; all 0
now, app judge). Most of the file opens with one guard, `G < 4 || in_range() || in_state()`, two `static inline u8` predicates.

**A path point setter (3286 -> 0).** `lui; addiu; lhu; .. sh` on a halfword or pointer global that is tested and then set is a pointer
local, `{ s16 *q = &G; if (*q & 4) { .. *q = 3; } }`; a pointer global kept in `$s0` across a call and compared with its result is
`void **r = &G;`. The point's members are cast reads (`*(s16 *)((s8 *)pt + 2)`), so each load waits for the float store before it
(as members 970). The library gets there with `global_struct_wrap` twice after the guard chain and the flag's block pointer.

**An action's end (5870 -> 4415 -> 1065 -> 0).** The target holds a callee's `jal` and the guard's range test twice, then one copy of
the rest: the tail was the matched neighbour just before it in the file, inlined in both arms, `if (f()) { return; } reset(K); start(G, 0);`.
Pasted unchanged as `static inline` it is exact. Written out: the tail at the end of both arms (1065), and a local for the
argument loaded before the guard together with the neighbour's own statement order and cast read (0; the local alone 590, order and
cast alone 530, both without the second copy 3490).

**A keyframe setter (5700 -> 4665 -> 1335 -> 460 -> 0).** m2c shows a symbol a member, each with `lui $at; addu $at, $at, $s1; swc1`:
one record array of stride 0x2C. Scalar casts at the same addresses stay at 880 with everything else right, because a load through a
pointer may not pass them. Then each arm's own stores in place of two joined float locals, the word copied straight after the
pointer's store, and `s16` parameters. Only one of the twenty orders tried for the first five stores is exact (180 next).

**A path segment setter (7795 -> 4855 -> 4655 -> 625 -> 120 -> 60 -> 0).** `lhu 0($v0); addiu $v0, 2` six times is `*p++` into halfword
locals, not a new pointer a step; the goto pair behind two `subu; bltz` tests is `ABS(a) < ABS(b)`; the flag is stored before the
last converted float in each arm. Here the pointer load and the record's word had to be cast reads (the pointer as a member 390, the word 120).

Rules: decomp-repair `early_return_arms_tail_into_both_arms`, `pointer_global_read_once_before_guard_chain` (#6726),
`m2c_symbol_offset_stores_record_array_members`, `arm_float_pair_member_stores_into_arms`,
`stored_pointer_word_copied_before_float_run` (#6743), `m2c_halfword_run_postincrement_cursor`,
`m2c_absolute_differences_compared_goto_ternaries` (#6751). With them each draft goes to 0 by library steps alone.

Failed before: every family from the saved bests stalled at 5220 on the second, and had reached 845, 2010 and 2065 on the others when the
cap of judged variants (400, 1500, 1500) ended the run; a record version of the keyframe setter with the
parameters copied to early locals scored 6005, worse than the draft. The scores are of single functions; the cast-or-member difference
(120 to 390 points here) is the controlled part, undone and redone with nothing else changed.
