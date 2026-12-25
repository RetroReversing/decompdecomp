---
title: A screen drawer's repeated "store x, store y, draw" runs are one inline with s16 parameters (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A 392-instruction N64 score screen drawer: some twenty sprites placed and queued one after another, a loop over a ten-bit
pin mask, and a loop drawing a ball's track from a table of doubles. The target loads x before it stores y, stores y
first and leaves x's `sh` in the call's delay slot.

**The source.** A matched function of the same game had the helper, and with it a typed rewrite scored 5850 at the first
compile and 1895 after the loops:

    static inline void drawAt(Sprite *s, s16 x, s16 y) { s->x = x; s->y = y; queueDraw(s); }

The steps to 0 from the m2c draft (8720), each as a decomp-repair rule, scores from the app's judge:

| step | rule | score |
| --- | --- | --- |
| two arms with the same tail as `x + (c ? A : B)` | `arm_member_sum_constant_shared_tail_ternary` | 8280 |
| both values in `s16` locals before the stores, as the inline does | `store_pair_call_staged` | 1665 |
| a row's first word is a double (`ldc1 0x0`) | `row_record_first_word_as_double` | 1325 |
| `v = c << 16; v >> 16` is `(s16) c` | `m2c_shifted_counter_shadow` | 975 |
| the counter's step at the end of the pass | `counter_step_before_draw_to_continue` | 855 |
| mask loop: test at the top, `s16 mask; mask <<= 1; if (mask < 0)` | `stepped_mask_temp_sign_test_top_exit` | 310 |
| the row index of a call's last argument in a local | `call_last_argument_row_index_block_local` | 10 |
| the scaled index before the table's base | `row_view_symbol_scaled_index_first` | 0 |

What to read in the target:

- `lh` instead of `lhu` for one draw of a run (`lh; addiu; sh`): the sum went through an `s32` before the `s16` parameter
  (`s32 x = p->x + 0x30; drawAt(&S, x, y);`). m2c marks it: `(s16) ((s16) x + K)` where the others read `(s16) (x + K)`.
- An element's address worked out before a call and loaded after it (`addu $s0, $s1, $s0` in the call's slot, then
  `ldc1 0x10($s0)`): in typed C the element is the comparison's left operand, `if (rows[i].z > f(p)) break;`. With `f(p) <
  rows[i].z` the address is formed after the call and the frame is 8 bytes short (2383 -> 0).
- Every double in an even register: `-mfp32`. The function's profile had `-mfp64`, where the exact C scores 135 with
  register rows only.

Failed: a `Pin *` local for the element adds the base first (`addu $s0, $v1, $s1`); `for` and plain `while` loops rotate,
the target's two loops test at the top (a block with a declaration round the test, as in
`sn281-packet-strip-drawer-loop-tests-at-top.md`).

One function's evidence. The rule steps are controlled (each undone alone and redone by its rule); the reasons given for
the loads are read from the output, not traced in a dump.
