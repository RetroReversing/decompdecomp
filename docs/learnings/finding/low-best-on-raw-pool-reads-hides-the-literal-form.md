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
| object constructor, 37 instructions | 60 | 960 | the byte just stored read back as the call's argument, `f(p->id, p)` for `f(arg0 & 0xFF, p)`, and its neighbour's zero store next to it (the first alone 120; also 0 on the raw reads) | 0 |
| sin() in double, 70 instructions | 60 | 365 | the locals holding `0.0`, `1/pi` and `-0.5` written inline; one coefficient respelled (below) | 0 |
| moving object update, 110 instructions | 60 | 550 | each sum set to `0.0f` and the counter started in the `for` (520 alone), the third component's local dropped and the components in x, y, z order (45 alone) | 0 |
| platform state machine, 272 instructions | 60 | 360 | the guarded do-while on a copied bound as `for (i = 0; i < D_80052774; i++)`, the word its own scalar extern (as `D_80052770[1]` 3175) | 0 |
| two copies of a nearest-object search, 129 instructions | 80 | 355 | the local holding the last literal written inline | 0 |
| ground effect, 89 instructions | 70 | 70 | the pointer global read by address as an `extern` (10 alone), the hand-expanded conversion as `(u32) f` (60 alone); also 0 on the raw reads | 0 |
| lowest vertex test, 95 instructions | 80 | 355 | the test after the `if`/`else` written in both arms on the literal, `if (h < -0.8f) { f(); break; }` (once, inline, 565) | 0 |
| path row picker, 133 instructions | 85 | 985 | the sum stepped: `p = path->list; p += path->index;` (`float_sum_stepped_in_place` reaches it) | 0 |
| collision box set-up, 75 instructions | 90 | 390 | the fence opened, each vector's stores together, one zero store last (each alone 560 to 1955; decomp-repair `fenced_vector_stores_grouped_zero_last`) | 0 |
| beam drawer, 284 instructions | 90 | 4040 | two vector address locals and the local holding `1.0f` written at their uses (`address_locals_and_float_literal_argument_direct`) | 0 |
| credits scroller, 124 instructions | 100 | 400 | the default moved into an else arm (default-in-else-arm-leaves-a-jump-over-nothing.md) | 0 |
| animation chooser, 197 instructions | 100 | 700 | a position read as `*(s32 *)` beside a float comparison read as `f32` (`float_word_access_type`) | 0 |
| push-back with two distances, 264 instructions | 100 | 4300 | the second distance's squares in its sum, not in place, and its fence opened (10), the angle's first two terms in one statement (90 alone) (`fenced_squares_written_in_sum`) | 0 |
| two decision functions, 88 and 82 instructions | 110 | 900 | the local holding `150.0f` written inline (1685 alone) and the fence round it opened (725 alone) (`fenced_literal_limit_local_direct`) | 0 |
| angle to a target, 181 instructions (`-ffast-math`) | 175 | 180 | three locals holding literals written at their uses (`float_literal_local_inline` reaches it) | 0 |
| light list builder, 137 instructions | 200 | 2352 | the local set to `1000000.0f` before each of two loops written at its three stores (same family; as one chain stored in rising order 40) | 0 |
| spark emitter, 193 instructions | 190 | 810 | the loop's literals and its counter's start out of a `do { } while (0)` before the loop, and the fence opened (each half alone is worse) (`fenced_loop_preheader_literal_locals_direct`) | 0 |
| row of drawn columns, 380 instructions | 120 | 930 (literal zero alone) | a fenced stepped local as `col * 28 + 180` (60 on the raw reads), the callee's `s16` parameter declared `s32` with the literal | 0 |
| particle ring, 323 instructions | 135 | 7677 | the literals and the global's address out of their locals, two zero stores as one chain (`loop_held_float_literals_and_global_alias_direct`) | 0 |
| sprite list drawer, 282 instructions | 350 | 650 | every packet written as its macro's block, in cursor order, the palette load whole in both arms (45 with only the palette region), and the mode flag set after its packets | 0 |
| pickup update, 282 instructions | 635 | 1835 | a typed rewrite: the conversions as `(u32) f` into a `u8` local (an `s32` or `u32` local 2015), the global chain store in one statement | 0 |
| record position copy, 64 instructions | 255 | 255 (exact literal) | each float and halfword loaded into a local and stored by its own statement, in the target's order (a 12-statement move-one climb; reading the record in place 440) | 0 |
| fall test over two slot lists, 194 instructions | 235 | 835 | rewritten: `for` loops over the slots, the second record through a pointer set inside its guard, `return 1;` in the guard and after it (without the second one 1460, pointer set above the guard 950) | 0 |
| fading reticle, 220 instructions | 745 | 745 | rewritten: conversions as `(u32)`, two scalar externs for neighbouring words (as one record 645), one local stepped in place, `t -= 100.0f;` (165 without) | 0 |
| moving platform, 300 instructions | 755 | 2255 | rewritten: search as a `for`, its value as a ternary, `v = T[i].id != -1 ? T[i].sound : 0;` (as an `if`/`else` 2005), one counter for all three loops (an inline search helper 2535) | 0 |
| wrapped menu text, 206 instructions | 835 | 1285 | rewritten: the best passed an unset local where the target keeps 100; `s16` parameters, the halfword table read through a cursor stepped in the `for` header (780 without) (`global_table_read_twice_header_cursor`) | 0 |
| vertex clip classifier (two loops) | 610 | - | a typed rewrite (3057): the transform's six float locals at function scope, shared by both loops, and `s16` flag words (937), z's sum before x's (795), every step in the `for` header (250), one plain sum an axis in the second loop | 0 |
| face facing and clip test | 610 | - | a typed rewrite with two inlines; the corner cursor stepped before each read, `b = c->v; c++; d = c->v;` (`c[1].v` 2385) (`corner_cursor_stepped_for_each_read`) | 0 |
| lift update | 740 | 3260 | both one-sided clamps whole, each limit in place (80) (`limit_goto_arm_to_clamp_in_both_arms`), the sub-step loop as `for (i = 0; i < count; i++)` with its speeds in place (the `for` alone 1200) | 0 |
| level start | 871 | 1771 | a typed rewrite (2510): neighbouring globals as one record (1390), `if (t[k].index != -1) i = t[k].index; else i = d[..];` (350) (`default_entry_table_reread_in_else`), the slot's address taken in the loop body (80 without) (`for_header_cursor_element_address_in_body`), a lone halfword global as a one-member struct (270 without) | 0 |
| star field, three loop nests | 1115 | 2260 | a typed rewrite, exact on its first compile: `positions[k]` in counted loops, a 0x30-byte matrix record | 0 |
| spot-light drawer, 253 instructions (`-ffast-math`) | 1145 | - | a typed rewrite (3887): `while (--n != -1)` (725), one float local for the squared distance, the squared projection and the falloff (430 with the last two in their own) and a counter for each loop (60), the count read before the pointer | 0 |
| light set-up, 255 instructions | 1270 | - | a typed rewrite (8657): the centre loaded once into three floats (2845), its x and z sums held in locals and stored after z (`point_outer_components_stored_last`) | 0 |
| warp-gate state machine, 394 instructions | 735 | 2515 | the hand-expanded conversion as a plain store to a `u8` member, `h.bytes[3] = G[0] * 100.0f;`, a masked constant address as its `extern`, `volatile` locals as `u32` | 0 |
| camera turner, 362 instructions | 830 | 5630 | rewritten: the best lacked one store; the arms' constants through an `s8` (sn-281-arm-constants-cse-already-holds.md) | 0 |
| enemy state machine, 494 instructions | 635 | 1535 | case labels read from the jump table; `if (p->f-- <= 0.0f)` for a local stored back less one (520 alone, `float_member_postdecrement_tested`); one call an arm for a picked float | 0 |
| ribbon trail drawer, 244 instructions | 2917 | 5907 | a typed rewrite: elements read by the counters, not through cursors (11182 to 3713), the inner loop's bound copied inside its guard, `if (n) { m = n; do { .. } while (j < m); }` (265 to 0) | 0 |
| sphere-mapped texture coordinates, 253 instructions (`-ffast-math`) | 2950 | 10331 | a typed rewrite: every step of a float product in a local of its own, set once (3435 with one local stepped in place) | 0 |
| logo screen, 182 instructions | 3055 | 3355 | a typed rewrite: the matched callee's own `s16`/`u8` prototype (6185 to 4526), the read table `const` (870), the default alpha set below the test (0) | 0 |
| list-node builder, 188 instructions | 1505 | not judged alone | a typed rewrite with the insertion tail written in each case and `default: ret = 0;` (515), the found flag and the result `u8` (0) | 0 |
| trail renderer, 431 instructions | 2173 | not judged alone | a typed rewrite: walked vertex pointer 14517, `v[k]` 11482, `verts[count + k]` 30, `count += 4` in the loop header (0) | 0 |
| menu page, 453 instructions | 2515 | not judged alone | a typed rewrite with `T[index]` written out (1335), the else call in both nested arms (0) | 0 |
| state switch, 395 instructions | 2755 | not judged alone | a typed rewrite with 14 case labels corrected from the ROM table (1780), a clear moved between two tests (0) | 0 |
| spheres against faces, 405 instructions | 3518 | not judged alone | a typed rewrite (5690), the model pointer set before the vector difference and the matrix read through a pointer (1975), class and callback locals above the stores (0) | 0 |
| display-list loader, 407 instructions | 1090 | none there | the SDK packet macros on one cursor (460), `&((Gfx *)texels)[offset / 8]` (85), the `~7` mask set in a local before the allocation (0) | 0 |
| tiled sprite in texture-sized rows, 236 instructions | 2205 | 60 (typed rewrite) | `for (; n >= 1.0f; n -= 1.0f)` instead of the step in the body | 0 |
| spotlight on room vertices, 282 instructions | 2225 | 3225 (typed rewrite from the matched sibling) | scalars before the vectors, the two squared limits in reused locals, the group's address in a pointer local | 0 |
| ambient sound chooser, 442 instructions | 1375 | 1975 | the global stepped before its test against a local limit, a `u8` shade local replaced by the global (920), two arms ending in one shared call, labels from the ROM table (0) | 0 |
| sound-track selector, 413 instructions | 1530 | 1530 (no literals) | typed rewrite, the helper's track store first, `actors[n++]` for a cursor (840), pointer globals as arrays (0) | 0 |
| boss state step, 533 instructions | 4275 | 7875 | a typed rewrite (6155), byte stores after the flag update and an inline that sets the target position (4535), separate `s16` locals (2530), a narrow copy of the mode (0) | 0 |
| object spawner, 445 instructions | 4505 | 5405 | a typed rewrite (14075), tables `const` and read by subscript (2980), the -1 local set after the stores (665) | 0 |
| trail and flare drawer, 492 instructions | 5480 | 5630 | a typed rewrite with the switch labels from the ROM table (9340), `u32` alphas (6715), `points[i][j + 1]` (5920), an inline divide on its own parameter (3625) | 0 |
| enemy update with a random patrol, 343 instructions | 9055 | not measured | a typed rewrite (1955), the paired halfword stores in the other order (1935), one call per arm for `f(c ? 25.0f : 17.0f)` (0) | 0 |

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

The rows from the object constructor down were added by a fourth session; all are the app's matches. Two reads of one literal in a loop, one in each
arm, are hoisted together in their own place and the arms' tests are joined afterwards, which a single read or a local does not give. Library:
`stored_byte_member_reread_as_masked_argument` (#6445), `absolute_pointer_word_read_as_extern`, `float_test_after_if_else_into_arms_hoisted_literal`,
`guarded_global_bound_do_while_scalar_for` and `damped_components_zero_sums_split_literals` (#6483).

A right literal can still give a wrong word. The sine's pool holds 3de61246 1fffffff, and `1.605904437207428e-10`, that value's own decimal, was
assembled as 3de61246 20000000; `1.6059044372074283e-10`, the decimal of the latter, gave the ROM's word. The isolated judge showed a score of 1 and no
differing row, the app 4200 and "your data for D_... differs from the ROM". So when only data differs, try the decimals one unit in the last place
either side, with 17 digits (request 1798254417-2187).

The seven rows with a best of 610 to 1270 were added by a fifth session; all are the app's matches. At that distance the saved best was not patched, the
lift update aside: a typed rewrite read off the target started worse than the best (up to 8657) and was exact after at most five edits. Library:
the rules named in the rows (#6690, #6699).
