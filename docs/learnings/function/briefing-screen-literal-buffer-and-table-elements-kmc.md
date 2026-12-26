---
title: A briefing screen: a literal copied into a block's own buffer, and table elements m2c names as scalars (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 615-instruction N64 mission briefing screen: scissor packets for an opening window, a three-case switch, a list of
messages and a text built in a frame buffer. The saved best was m2c's draft at 26812. C written by hand from the target
judged 3362 at the first compile and 0 after four edits; the app's judge accepted it as byte-identical. The profile
was not changed.

Judged from the first candidate: the literal copied with `strcpy` into its buffer instead of initialising the array
(3362, with `lwl`/`lwr`) and the buffer given 32 bytes, 760; two compares mirrored to `arg1 > f(x)`, 720; the call's
result kept in a `u8`, 500; a whole `strcat` call in each arm instead of one call after a picked argument, 0.

What each shape is worth, one edit undone in the exact source:

- `char denied[32]; strcpy(denied, "...");` in the block that uses it. GCC expands the copy of a known literal into word
  loads and stores; `char denied[32] = "..."` is 3530 and `char denied[] = "..."` 2582. The size shows only in the
  frame: 28 and 32 bytes are exact; 16, 24, 33 and 36 are 27 off, and so is the buffer declared at function level.
- An element of a table of 6-byte records, `icons[8].id`, which m2c names by its own address as a scalar extern: the
  scalar is 2690. GCC assumes a store through a record pointer cannot reach a scalar extern, so the scheduler lifts its
  load above the packet's stores. The table's element stays behind them.
- The literal copied word by word, as m2c drafts it: 1403.
- One call after an `if` that picks its argument: 1426 (`selected_argument_call_split` recovers it).
- A halfword counter's old value tested by its step, `if (step++ >= 3)`. m2c splits it into a compare, a store and a test
  of the compare's result: 5884 -> 4973 on the draft, three steps at once.

From the draft with no hand edit, decomp-repair #7342's five new and two extended rules (in bold) carry it: `typed_draft` 10011,
`selected_argument_call_split` 8707, **`m2c_string_literal_words_strcpy`** 8100,
**`branch_slot_shift_copies_narrow_argument`** 6913, **`outer_and_last_arm_same_joined_and`** 5884,
**`m2c_global_old_value_test_postinc`** 4973, **`scalar_extern_element_of_declared_table`** 3894,
`sibling_call_arity_normalize` 2401, `call_into_arms` 1734, `or_chain_order` three times 709, `constant_local_narrow`
489, `slot_web_fold` 294, `conjunct_relational_mirror` 274, **`stack_text_buffer_extent`** 220,
**`record_first_word_argument_read_lhu_parameter`** 20, `relational_operand_mirror` 0.

Failed experiments: before those rules a `prove_chain` run over the library's families stopped at 2309 when its cap of
5000 judged children ran out, on a path that took `chain_tail_hoist` and `member_alias_pair` first.
`scalar_extern_read_as_unsized_array` rewrites every scalar extern at once and took a 3700 state to 9003.

Controlled: the literal, buffer size, table element and picked argument lines, each one edit away from the exact source.
The chain's scores are one function's; the order was given by name, not found by a search.
