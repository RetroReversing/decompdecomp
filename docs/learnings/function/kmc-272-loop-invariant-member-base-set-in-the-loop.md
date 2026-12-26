---
title: A record walk that starts at the member (`addiu $s0, $a1, 0xC`) indexes from a base set inside the loop (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 72-instruction N64 pool release (`assetLoaderFreeEntries`) under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`: three loops over
16-byte records, each freeing and clearing the word at 0xC. Signs in the target: the cursor is set after the zero-trip test to the
array plus 0xC and the member is read at `0x0($s0)`; the frame has 24 bytes nothing uses, 8 a loop.

The source change, and the measured result before and after (scores, the judge used):

`for (i = 0; i < pool->count; i++) { s32 *b = &entries->block; if (b[i * 4] != 0) { memFree(b[i * 4]); b[i * 4] = 0; } }`, the three
arrays read into locals first, in the pools' order: 0, and in the app. loop.c moves the invariant `entries + 0xC` out and starts the reduced
cursor there. The saved best (95) had guarded `do` loops with a stepped cursor and a `volatile u64 scratch[3]` for the unused 24 bytes.

Failed experiments that would otherwise be repeated:

- The index with the member's offset in it, seven spellings (`e[i].block`, `&e[i].block`, `(e + i)->block`, `((s32 *) e)[i * 4 + 3]`,
  `((s32 (*)[4]) e)[i][3]`, `*(s32 *)((u8 *) e + (i * 16 + 12))`, `((s32 *) &e->block)[i * 4]`): all 1500. The cursor stays at the record, `0xC($s0)`.
- A cursor stepped in the source: 350 in the `for` header; 14 in a guarded `do`, with the frame 24 bytes too small.
- The three pool headers or entry pointers in a frame array or record, to explain the 24 bytes: 4942 and 4572.

What is controlled evidence and what is one function:

One function, three loops of it. Rules `m2c_guarded_offset_cursor_loop_invariant_base_for` (95 -> 59),
`m2c_member_pointee_reads_field_order` (14), then the family `unused_frame_padding_drop` (0).
