---
title: An arena set-up with inlined byte clears was old_agbcc; its best tuned under agbcc pointed the wrong way
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-28
---

A 194-instruction GBA function checks four words for alignment, stores a block's address in a global pointer, clears the
record there and carves six tables out of the rest, each cleared by the same byte loop (`cmp r0, #0; beq; movs r4, #0;
strb r4, [r2]; adds r2, #1; subs r0, #1; cmp r0, #0; bne`). The game's default is agbcc; this function is exact under
old_agbcc `-mthumb-interwork -O2`. Its neighbour, 72 instructions, matched under the default.

The saved best had been tuned under agbcc to 70, with only register rows left (which register holds the second load of
the global pointer, and every reload register after it), and scored 115 under old_agbcc. A typed rewrite from the listing
scored 720 under agbcc and 0 under old_agbcc (fast_judge, then the app's exact trial).

**The rewrite.** A record for the global (`extern Game *G;`, every field `G->x = ..`), one cursor stepped with `mem +=
n * K`, and the clear as a `static inline` helper that copies its arguments, the count first:

    static inline void clear(void *ptr, s32 count) {
        s32 size = count;
        u8 *dst = ptr;

        while (size != 0) {
            *dst++ = 0;
            size--;
        }
    }

Undoing one thing at a time from the exact source, under old_agbcc:

- the helper looping on its own parameters: 310 (the pointer's `adds r2, r1, #0` comes before the count's load);
- the alignment tests returning 0 themselves instead of a `goto` to the function's last `return 0;`: 970;
- the helper as a macro over the same two locals (one compile, with an earlier spelling the same otherwise): 525. The
  target's size is `lsls #4; adds #0x40` and the cursor's step `adds #4; lsls #4`, both from `(n + 4) * 0x10`; the macro
  gave the second form twice.

**From the machine draft.** Six mechanical edits also reach 0 under old_agbcc: the literal address as an `extern`, the
clear's counter `s8` as `s32`, m2c's word store through the byte cursor as a byte store, the global's store chained with
the cursor's set, the numbered cursors as one local, and the last step taken out of the call's argument (`p = p + E; if
(f(a, p) != 0)`). decomp-repair #7836 added the two the library lacked on Thumb
(`thumb_cursor_last_step_before_call`, `pointer_step_word_store_byte` for `strb`); with them prove_chain went 3485 -> 655
-> 0 in 36 judged variants, given the six families by name.

**What failed.** About forty small edits of the 70-point best by earlier agents (declaration order, local types, statement
order), and 400 library children of it under old_agbcc: nothing below 115. Its hand-built constant (`v = 0x9A; v <<= 1; t =
b + v; v -= 0x20; *(q + v) = t;`) has to become two plain offsets first (`thumb_staged_constant_step_as_two_offsets`).

So: when a best has only register rows left under agbcc and the target rotates its scratch registers from one load to the
next (`ldrb r2`, then `ldrb r4`, for the same field), judge a plain typed rewrite under old_agbcc, not the tuned best.

Controlled: the undone edits above, on this one function. The advice in the last paragraph is one function's.
