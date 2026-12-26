---
title: "An inventory drawer from its file's records: a wrap-around neighbour stored in each arm, else arm first, and an elapsed-time test as a u8 helper (KMC GCC 2.7.2)"
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 982-instruction N64 inventory screen: input, two lists rebuilt from a slot table, the previous, current and next entry
of each list, two loops that draw up to three icons with a count, and a fading icon. The saved best (23004) was m2c's
untouched draft. Written once from the target with the slot record, prototypes and list-building helper of the matched
functions beside it, it was 5146 at the first compile and exact five edits later.

Edits, each on top of the last (the app's judge):

1. The text buffer 16 bytes smaller, `char buf[4]` (8 is exact too; 12 and more leave the frame too large): m2c sizes it to the
   whole hole in the frame, but in a function with loops part of that hole is stale slots nothing reads. A table member
   read in place after a run of stores (`if (T[G].kind == 0x19)`), not into a `u16` local (that keeps an `andi`: 100). An
   elapsed-time test as a `static inline u8` helper whose two arms each end `if (over) { return 1; } return 0;`
   -> 2990.
2. The three neighbours of each list as separate globals -> 1985. Not needed in the end: arrays of three match as well.
3. `prev = (i != 0) ? list[i - 1] : list[n - 1];` as an `if`/`else` that stores to the global in each arm. The store
   ends the arm's block, so the next statement's loads can't be scheduled above it; cross-jumping merges the two stores.
   -> 400.
4. Two rows left, `bnel $v1, $zero` where ours had `bnez` with the same delay slot: the arms the other way round,
   `if (i == 0) { last } else { list[i - 1] }`. The branch then takes its slot from the arm it jumps to. -> 0.

The elapsed-time test (`t / 60` or `t / 50` as a global says, against a limit):

- `return x >= n;` in each arm of the helper: 1100, the limit is a constant after inlining and becomes `slti; xori`.
- The same test in the caller, as m2c drafts it or with both arms `f = 1; else f = 0;`, with a `u8` or an `s32` flag: 1100;
  the target's `andi 0xFF` before the test is lost. A helper returning `s32` with `& 0xFF` at the call: 1100.
- `static inline u8` with the time as a parameter, or read inside: 0. One arm drafted the other way round
  (`if (x < 5) return 0; return 1;`): 320.

Both `(id != 0x19) & (id != 0x26)` and plain `&&` chains on a local give the target's non-short-circuit pairs.

From m2c's untouched draft the library now gets there alone, each family once in this order (`branch_orientation` twice):
`m2c_shifted_counter_carried_step_for` 19239, `two_arm_limit_flag_u8_inline_predicate` 18139, `call_buffer_two_loop_slots_trim`
18139, `typed_draft` 5684, `call_negative_byte_literal_unsigned` 3284, `halfword_difference_shift_as_product` 1506,
`switch_if_chain` 846, `o0_step_spelling` 416, `branch_orientation` 16, `halfword_externs_signed_by_loads` 0. What it taught:

- `K - ((n - i) << 5)` taken as a halfword is narrowed to the unextended `n` and `i`; `(n - i) * 32` is not, and gives the
  same `subu; sll`. With the shift one more saved register is live: 1876 on the matched source.
- `extern u16 G;` read as `(s16) G` gives the same `lh`, but the frame is 16 bytes too large until every such global is
  declared `s16`: 16, and still 16 with one of the two.
- Members of one record that m2c gives a symbol each (`*((M2C_UNK *)((s8 *)&D_800A8E9E + (*p * 0x10)))`): an array of rows per
  symbol is exact; a cast of the symbol's address to a row pointer is not (7129 as drafted, 4389 with the cast, 0).
- A greedy chain takes `typed_draft` first (7309) and ends at 541: that child reads a pointer member as a byte where the row
  offset was a shifted counter. The loops have to be written as `for` first.

Controlled: put back one at a time on the matched source, the library's `branch_orientation`, `inverted_clamp_store_arms`,
`override_store_split`, `call_negative_byte_literal_unsigned`, `single_use_inline`, `duplicate_tail_call_into_if_else_arms`
and `loop_counter_block_scope` close their edit alone. The others had no family: decomp-repair rules
`two_arm_limit_flag_u8_inline_predicate` (1100 -> 0), `call_buffer_two_loop_slots_trim` (16 -> 0),
`halfword_difference_shift_as_product`, `halfword_externs_signed_by_loads`, `m2c_unknown_symbol_rows_by_load_width` and the
guarded sites of `m2c_shifted_counter_carried_step_for`. Why the frame shrinks in the two 16-byte cases is a hypothesis
(stale slots of deleted shifts), not read from the dumps. One function.
