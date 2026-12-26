---
title: Debug box drawers: every vertex field through the global cursor, and the colour sums in two shared u8 locals (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbouring N64 functions, 343 and 372 instructions, each writing eight 16-byte vertices, a matrix and sixteen display-list
commands. The target reads the vertex cursor again (`lui; lw`) after every `sb`, never after an `sh`; saved bests 5580 and 5307.
Both are 0 (the app's judge) from the target with typed records:

- A vertex is one macro on the global, `G->x = X; .. G->s = G->t = 0; G->r = R; .. G->a = 0xFF; G++;`. A byte store may alias the
  cursor, so GCC loads it again; m2c's mixture of a copy and the global is only that.
- A command is one block, `{ Gfx *_g = cursor++; _g->w0 = ..; _g->w1 = ..; }`, and the matrix cursor steps in a statement after its
  command, not inside the word (2290 -> 1480).
- Where the colours are sums (`r + 0x10`, `b + 0x20`), each is staged in one `u8` local for all eight vertices.

The last one, in the 343-instruction drawer (the first vertex plain, the rest as shown):

| the sums | score |
|---|---|
| written in the store | 1480 |
| `s32` locals of the function, one for red and one for blue | 600 |
| `u8` locals of each vertex's own block | 1350 |
| a `static inline` function with `s16` and `u8` parameters | 410 |
| `u8` locals of the function | 0 |

A local set once a vertex is one value for the global allocator, so all its sums get one free register (`addiu $t2, $a2, 0x10`
eight times, never `$a2` itself at the last one). Where the assignment stands in the macro made no difference. The twin with
constant colours needs no locals (0 at once from the first one's macro, with `mtx = *src;` for its copy loop).

From m2c's untouched drafts the library reaches 0 in both: 12668 and 9784, by the rules of decomp-repair #6655
(`m2c_packet_chain_matrix_step_below`, `packet_matrix_step_after_its_command`, `m2c_vertex_run_through_global_cursor`,
`shared_vertex_byte_sum_locals`, `m2c_translation_row_steps_ascending`) with `m2c_gbi_chain_cmd` and shipped record families. Two of the
steps score worse alone (9784 -> 10809, 5884 -> 8534).
