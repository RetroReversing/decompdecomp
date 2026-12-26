---
title: A best of 5 to 20 on raw pool reads is a dead end: the literal form scores far worse, mostly by the judge's charge, then one edit is exact
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: twelve functions of one N64 game whose modules
are linked without their KSEG0 bit (22 to 350 instructions). The target loads its float pool with `lui $at` then
`lwc1` or `ldc1`, and the saved best reads it by address, `*((f32 *) 0x1005E0)`. Every instruction agreed but one to
four register rows, or one branch offset, for hundreds of attempts. This is what
raw-pool-literals-unrelocated-overlay.md describes, met from a best that a search had already tuned on the wrong form.

The source change, and the measured result before and after (scores, the judge used): read the words from the ROM (the
function's `rom_offset` + (address | 0x80000000) - the function's address), write them as literals, and expect a worse
score. Isolated judge; the final sources are the app's matches:

| Function | saved best | literals only | then | score |
|---|---|---|---|---|
| distance falloff, 35 instructions | 5 | 930 | the product local written into the parameter, `arg1 = arg1 * 1.5f` | 0 |
| particle emitter, 135 instructions | 10 | 2155 | the loop's `f32 life = 8.0f;` written as `8.0f` at each read | 0 |
| pow(), 93 instructions | 20 | 2270 | the locals holding `0.0` and the first `1.0` written inline | 0 |
| particle spawner, 119 instructions | 20 | 2100 | four locals holding literals (one set twice) written inline | 0 |
| object message handler, 188 instructions (`-ffast-math`) | 20 | 3645 | the literal locals written inline, inside two loops too (3635), then the whole-body `do { } while (0)` opened | 0 |
| sub-step integrator, 80 instructions | 27 | 612 | the local holding one product written inline, `vy += accel.y * 0.1f` | 0 |
| timed emitter, 235 instructions | 50 | 1050 | an unsigned count and one `for` in place of a count ladder and a skip `goto` (1000), then a record's fields as members | 0 |
| text drawer, 108 instructions | 30 | 630 | the dead `startX = x;` dropped and the narrowed call result in an `s16` local, `{ s16 w = f(a, b); x = (320U - w) / 2; }` (each alone 508 and 30 on the raw reads) | 0 |
| texture rectangle drawer, 222 instructions | 30 | 1230 (four of its twelve words) | the hand-expanded float to unsigned conversions as `(u32) f`, the packets as the SDK macros write them | 0 |
| height probe, 114 instructions | 35 | 2135 | the table declared `const` and its read moved from a local above a store into the call's argument | 0 |
| distance test, 22 instructions | 40 | - | a plain rewrite, `if (d < r * r) return d; return -1.0f;` (`d = -1.0f; return d;` 915, the ternary 870) | 0 |
| swept-sphere test, 242 instructions | 45 | 945 | the table entry's three pointers read as record members, not casts on a byte cursor (also 0 on the raw reads) | 0 |
| door state machine, 350 instructions | 60 | 960 | real `switch` statements, labels read from the ROM's jump tables, and `s32 groups[2] = {1, 4};` as an initialiser | 0 |

Most of the jump is the judge, not the code. While anything else differs, each literal costs 300: its `lui` and its
load name a symbol where the target has a bare number, 150 a row (request 1798246709-179b). In the first row that is 900
of the 930; its real difference is six register rows (30), still more than the best's one. So on such a game compare
literal forms by their differing rows other than those pairs, never by the score against a raw-read best.

Why the literal matters: an absolute read is a memory load, which a store or call may change, so the compiler gives each
use its own pseudo and orders it with the stores. A pool constant is shared by cse and hoisted by loop.c. The leftover
rows are the search's substitutes for that (constant-holding locals, `do { } while (0)` fences, `(void)&v;`, dead loop
counters), and once the literals are in, the substitutes are what differs.

Other ways to the same bytes, for the emitter: with a plain `for` loop and inline literals the loop hoisted `1.0f` too, a third
saved float register (2437). A pass-through `static inline` around either random-number call in the loop gave 0. loop.c
weighs a constant that is read once against the loop's instruction count, and the helper's copies raise it from 52
before they vanish.

Failed experiments that would otherwise be repeated: on the raw reads, declaration order, block scope, comma order and
goto forms of pow() all left the 20 or made it worse (485 recorded attempts). Spelling the emitter's stores as one chain,
two statements or an inline setter changed nothing while `1.0f` was hoisted. A fence around the float-to-`u32`
conversion costs a match (2550): its result must stay a temporary that is copied after the next load.

The last three rows were added later the same day by another session. The message handler was also 0 at the first compile
of a plain rewrite, and opening its fence without the inlining changes nothing (3645). From the literal form the library
finishes the integrator (`loop_step_slide`) and, once the locals are inlined, the handler (`explicit_loop_backedge`); it
makes no child for the inlining itself (requests 1798246856-0cbb, straight line, and 1798247312-8522, loops and arms).

Library: `float_literal_global` and `double_literal_global` write the literals, but on 2026-12-26 neither they nor
`float_literal_words.py` read the `(0x1005E0 >> 16)` spelling of these listings (on the repair list). Until then write
them by hand. After them, decomp-repair rules `condition_product_into_float_parameter`,
`block_initialised_float_literal_inline` and `loop_float_call_through_inline`, or the older `void_address_fence_strip` then
`block_float_literal_inline`, reach 0 in the isolated judge from the literal form.

What is controlled evidence and what is one function: each row is one function; the scores of single edits were measured
by putting one back into the exact source. The loop.c threshold is read from its dump and from GCC's public source, not
traced in SN's build.

The rows from the text drawer down were added later the same day by a third session, from the isolated judge. The door state machine's best jumped
through the raw tables with labels in the wrong order (event 3 is the default, not "back to idle"): a score of 60 says nothing about labels. Library:
`narrowed_call_difference_block_local` (#6358), `call_table_argument_above_store_const` (#6369), `byte_cursor_entry_pointers_record_members`
(#6397), `frame_array_constant_stores_initialiser` (#6404), `squared_distance_sum_order_two_returns` (#6437); the conversions are on the repair
list (1798248179-2bc6). The door state machine was exact in the isolated judge only when this was written.
