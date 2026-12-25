---
title: IDO -O2 flag ladder in a counted loop - `continue` in every arm puts the store before the next pass's end address
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 526-instruction N64 fighter-select sprite set-up: a vehicle state picks a colour mask, then a `switch` on a mode
claims sprites and sets their frames from flag bits. The saved best was 5291 after 39 attempts. Typed source written from
the target scored 1191 at the first compile and 0 with the steps below, the same under ido-5.3 and ido-7.1 (the recorded
profile was kept; both `-ncc` profiles gave 10514 on the first compile). Scores are the isolated judge's.

The loop fills a frame array from a byte table:

    for (i = 0; i < menu.count; i++) {
        if (T[i] & 1) { frames[i] = 0x17; continue; }
        else if (T[i] & 2) { frames[i] = 0x18; continue; }
        ...
        else { frames[i] = 0x17; debugPrintf(..); debugPrintf(..); continue; }
    }

- **`addu $v0` (the end address of the strength-reduced cursor) before the arm's `sw`, where the target has `sw; b; addu`:**
  uopt puts a copy of the end address in every arm. With `continue;` ending each arm the store comes first; with a plain
  `else if` ladder it comes last (0 -> 660 with every `continue` taken out of the exact source).
- **The last arm needs its `continue` too**, though it changes nothing in C: without it the reloads after the two calls are
  ordered otherwise (180).
- **The table is an extern of its own**, `extern u8 T[]`, not a member of the record that holds the count, although it lies
  inside that record: as a member, `lbu $v0, 0x1d($a1)` for `lbu $v0, ($a1)` (450).
- **The debug printer is `void`.** Declared to return a word (m2c's `M2C_UNK f();`) it keeps `$v0`/`$v1` out of the loop: 135.
- **The frame** wants four words below the array: the counter, the mask, the first call's result and one sprite id
  (`id = uvSprtGetId(); p->sprite = id;`). A local that only passes one call's result to the next call takes no word (6).

No effect on the store order (660 each): `while` or `do` for the `for`, the header on three lines, the arms on one line
each, `*(frames + i)`, `menu.count > i`. Worse: explicit cursors (11804), the flag byte in a `u8` local (3715), an unsigned
counter (3703), the whole ladder on one line (1260).

From m2c's untouched draft: 8526 -> 0 with `prove_chain.py`, by the rules `m2c_byte_ladder_frame_cursor_for_continue`,
`m2c_switch_constant_arms_shared_frame_store`, `m2c_member_temp_tested_then_passed_in_place` and
`m2c_frame_words_after_array_elements` (decomp-repair #5847) with `m2c_ranged_switch_else_joined_tail`,
`m2c_neighbour_jump_table_cross_labels_drop` (#5846), `m2c_unknown_return_callees_void` and `ido_sp_frame_gaps`. m2c reads
the first jump table on into the next one, so a draft with `case 12: goto switch_1_12;` has cases the target's bounds
test never lets through.

The numbers with "0 ->" and those of the table, printer and last `continue` are controlled (one thing undone on the exact
source); the rest were measured on the way. Why `continue` moves the store is not read from the compiler: a hypothesis is
that it gives each arm its own jump to the step, so the end address is added at that jump. All of it is one function.
