---
title: A display list start: one packet pointer per block, and a reloaded flag that is an array element (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 leaf of 32 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`: it waits while a frame's busy byte is set (index
`lbu; andi 0xFF`), takes the frame's display list pointer, writes a two-word packet and, when a word global is not zero, a second
one holding that word. The target keeps the word's address in `$a1` and loads it twice, on both sides of the packet's first store.

The source change, and the measured result before and after (scores, the judge used):

The saved best (345, 15 register rows) shared one packet pointer `q` between both packets. fast_judge, then the app:

| edit | score |
|---|---|
| `{ Gfx *_g = g++; _g->w0 = ..; _g->w1 = ..; }` a packet, each its own block local | 0 |
| the word's `volatile` dropped and read as `extern s32 D[]; D[0]` (shared pointer kept) | 345 |
| both | 0 |

So the word needs no `volatile`: a read in-struct (an array element or a record member) is loaded again after the packet's store.
decomp-repair's `cursor_temporaries_as_block_locals` now does the first edit from the saved best in one step.

Failed experiments that would otherwise be repeated:

- The word as a plain scalar `extern s32 D;` or through an `s32 *` local: loaded once (1090).
- The index byte without `volatile`: 1400 in a `while`, 400 in a `goto` loop. The `andi` after its `lbu` and the reload after the
  wait are the volatile read's; it is a flag another thread writes, not a hardware register.

What is controlled evidence and what is one function:

One function. The scalar, array, record and volatile forms of the word were each measured with the rest of the exact source.
