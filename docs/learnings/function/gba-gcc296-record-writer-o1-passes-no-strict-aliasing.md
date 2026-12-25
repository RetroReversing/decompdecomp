---
title: GCC 2.96, a record writer exact only with -O2 passes at -O1 and -fno-strict-aliasing (GBA)
kind: function
compiler: camelot-gcc -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -foptimize-sibling-calls -fcse-follow-jumps -fcse-skip-blocks -fgcse -fexpensive-optimizations -fstrength-reduce -frerun-cse-after-loop -frerun-loop-opt -fcaller-saves -fforce-mem -fschedule-insns -fschedule-insns2 -fregmove -fno-strict-aliasing
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 122-instruction Thumb function that checks a record's
flag, patches a 0x80-byte slot of a sector buffer and rewrites the record. `return 0` stands in the middle, straight after the
first test, and later tests branch back to it. The flags are those of
[gba-gcc296-o2-passes-at-o1-keep-the-constant-arm](../finding/gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md), but with
`-fno-strict-aliasing`: at the end the target has `str r0, [r4, #0x20]; mov r2, r8; ldr r3, [r2]`, the store before a load of the global
pointer it may alias. With strict aliasing the scheduler puts the `mov` first.

The source change, and the measured result before and after (scores, the judge used: the isolated judge, then the app recorded the
function and its copy at another address):

| Step | Score |
| --- | --- |
| typed source (records, the state as a global pointer, the buffer a symbol), plain `-O2 -freorder-blocks` | 3495 |
| the same, -O2's passes at -O1 | 2285 |
| the index `u32`, the halfword result kept in an `s32`, the state pointer in a local for the last store | 165 |
| `sector = v >> 6; k = v & 0x3F;` before the two state stores, the next callee returning a word nobody reads | 80 |
| `-fno-strict-aliasing`, with the state pointer in a local for those two stores | 20 |
| `p = buf + k * 0x80;` moved below the call it stood above | 0 |

The last step looks backwards: the target makes the sum above the call, and so does the compiler from the source below it.
Written above the call the sum is scheduled one row early. Which pass moves it was not checked.

With the last source, strict aliasing is 60 and plain `-O2 -freorder-blocks` 1480. Leaving out `-fregmove` is 1155 and `-fforce-mem` 10;
`-fgcse`, `-fexpensive-optimizations`, `-fcaller-saves` and `-fstrength-reduce` change nothing here.

The library already has the last step (`call_pair_order_load_sink`, 20 -> 0). From an earlier plain-C best (8311 under these flags) it got to
3940 in 400 judged variants: `sum_compound_steps`, `thumb_scaled_index_literal_base_symbol`, `scalar_storage_reuse`.

A sibling drawer of 104 instructions (`-O2 -freorder-blocks`) was 60 at its first typed compile, one swap in the entry block
(`mov r8, r0` against `lsls r1, r1, #3`), and 0 once its first callee, whose result it ignores, was declared `s32`. That callee's own
matched C does return a word. The app's extent held the next function too: a `push {lr}` straight after the literal pool.

Failed experiments that would otherwise be repeated: for the 20, thirteen spellings of the sum above the call (cast, subscript, record
member, comma, integer sum), all 20 or worse; the buffer as the literal `0x02033030` is 1900.

What is controlled evidence and what is one function: each flag was dropped alone on the final source of one function.
