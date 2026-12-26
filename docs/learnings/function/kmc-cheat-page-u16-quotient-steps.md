---
title: A pad count halved and divided by 7 in one u16 local, a cheat page exact at the first typed compile
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 287-instruction N64 cheat page (a line of text centred with spaces, a loop that waits
for a button, five key icons drawn through a jump table), its saved best m2c's untouched draft at 8411.

The source change: written once from the target, 0 at the first compile (isolated judge, then the app: matched, 0). The
record of the cheat table came from a matched function that reads it (`{ s8 keys[10]; u16 text; fn; .. }`), found by
searching the project's saved sources for the global. What the draft had instead, each step's score with only that edit
made on the draft, and with only that edit left out of the finished source:

| edit | alone (from 8411) | left out (from 0) |
|---|---|---|
| the icon table as records `icons[k].x`, not five pointers set above the loop | 5266 | 3287 |
| `n = (0xDA - width) / 2; n /= 7; while (n != 0)` with one `u16 n` | 6837 | 840 |
| the cheat table as records `T[page].keys[i]`, no byte offsets | 7217 | 2820 |
| `while (1)` with one `if (released() && (pad & 0x9000)) break;`, not two gotos | 7511 | 2085 |
| "may the buttons be read" as a `static inline u8`, a `return` an arm | 8001 | 830 |
| a `u16` counter in a `for`, not `s32` with masks | 8026 | 310 |
| the text buffer as `char [256]`, not `s8 sp28` | 8240 | 33 |

- `lui 0x2492; ori 0x4925; multu; mfhi; subu; srl 1; addu; srl 2` is `x / 7` for a 16-bit `x`. m2c calls the high word
  `h = x / 7` and leaves the correction, `(h + ((x - h) >> 1)) >> 2`, so its draft divides twice. 31, 63 and 127 have the
  same form with a last shift of 4, 5 and 6 (each compiled as a snippet).
- With the finished source's other edits in place: the correction folded to a quotient 440, the dividend a `u16` local
  60, one `u16` local for dividend and quotient 0. A signed `/ 2` or m2c's `(v + (v >> 0x1F)) >> 1` for the halving give
  the same code.
- The five addresses `$s3`-`$s7`, set between two calls well above the loop, are the compiler's own; so is the
  `lhu 8($s4)` in one arm: the original reads the next icon's `x` there (`icons[5].x` beside `icons[4].id`).

The library reaches 0 from the untouched draft with decomp-repair #7085's and #7106's rules, two ways:

- the greedy chain's own start: `typed_record_loops` with `m2c_high_word_quotient_u16_steps` 3252,
  `masked_counter_copy_ahead_of_step_u16_for` 2627, `default_into_else` 2077, `stack_object_extent` 2045, then
  `goto_draft_restructured` with `byte_table_and_invented_record_tail_one_record` in one combined step 0. The last rule
  joins the cheat table's two symbols (its key bytes a flat `s8` extern, its later fields an invented record): as two
  symbols GCC keeps one more value across the calls (937 with every other edit made);
- in order: `m2c_high_word_quotient_u16_steps` 7576, `ido_frame_local_shrink` 4431, `goto_draft_restructured` 4961,
  `default_into_else` 4271, `u16_counter_loop` 3871, `stack_object_extent` 3560, `typed_draft` 0.

Failed: the greedy chain left alone takes `byte_extern_sign_extend_volatile` (2442) and `volatile_record_members`, which put
`volatile` on RAM tables, and stalls at 1385 (on the repair list: a search lane without them).

One function; the scores are from the isolated judge.
