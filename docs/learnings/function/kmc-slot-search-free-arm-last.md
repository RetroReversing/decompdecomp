---
title: A slot search whose free-entry arm lies last, with narrow index, result and flag (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 function of 58 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`. It searches a counted array of 16-byte
entries for an id, else takes a free entry, else the oldest unlocked one, stamps it with the time and returns the
index. The target has two cursors (`$t0` and `$t0 + 4`), `andi 0xFFFF` on the index each pass, and `beql $v0, $zero`
to the free entry's arm, which stands at the loop's end. m2c's `goto` draft was at 970.

The source change, and the measured result before and after (scores, the judge used, fast_judge then the app):

A counted `for` over typed entries, `u16` index, result and id parameter, `u8` flag:

| the loop's body | score |
|---|---|
| `if (e->ptr == 0) { free } else if (e->id == id) { ..; break; } else if (..)` | 560 |
| `if (e->ptr != 0) { if (e->id == id) { ..; break; } if (..) { .. } } else { free }` | 0 |

From the draft, the same loop with word locals is 988, worse than the start; narrow index, result and flag 270; the
`u16` parameter 150; the result's element address as a byte sum (the draft added it to a `u16` pointer, a wrong
program) 0.

What to try next time, or what failed on the way:

The arm that a `beql` reaches at the loop's end is the `else`: turn the test round. The second cursor is the
compiler's own, not a local. Earlier rewrites (1280, 1475) had the shape but a word flag and index. decomp-repair rule
`goto_slot_search_free_arm_last_for` (#6591) takes the saved best to 0 in one child.
