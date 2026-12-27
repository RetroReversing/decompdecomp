---
title: A 1677-instruction textured panel drawer written once from its target: a texture macro per format, vertices through one stepped pointer, tails in both arms, a narrowed arm in a turn-round store (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-27
---

A function of an N64 game that draws one textured panel (a door, a beam, a scrolling wall) and steps its animation: render state by the
game's mode, one of three texture formats loaded, four vertices by the panel's kind, a display list for them, then the scroll or fade. Three
jump tables. Saved best 113655, m2c's draft damaged (a packet's word stored over the packet before it, a length multiplied by 0). Written once
from the target with the record of its matched caller and the vertex type of its matched callee: 1545 at the first compile with the frame and
all three tables right, then 700, 435, 310, 0. The function's own profile unchanged.

What gave the first compile:

- Each packet is a block on one cursor, `{ Packet *g = gfx++; g->w0 = A; g->w1 = B; }`; each format arm is the SDK's whole
  `gDPLoadTextureBlock` (every word with its `_SHIFTL`s, the texture's size read in place), its wrap masks `w == 32 ? 5 : 6`.
- Vertices: `v->x = ..; ..; v++; COUNT++;` for each one, `v` a local whose address another arm passes to a callee. The target's one load and
  stores at `+0x10`, `+0x20` with `COUNT + 1`, `COUNT + 2` are the compiler's folding. They are loaded again
  only after a pick between two heights ends the block.

What decided the rest, each figure the finished source with that one thing undone (standalone judge; the app's judge says 0 for the finished one):

- **`lui; ori; lw; ..; lhu $a1; lhu $a3; ..; sw; sw` where ours stores two packets and then loads the texture's width and height:** both are read
  into `s32` locals above the packets. In place: 940. `u16` locals: an `andi 0xffff` each (700 against 435, two other rows left).
- **A fade step that turns round, `if (p->step > 0) p->step = -p->rate; else p->step = p->rate;`, one `sb` too many:** 310. The target's
  negated arm jumps to another block's `sb`. `find_cross_jump` (jump.c) wants two equal insns before two jumps to one label, or one when a label
  stands right before it, so the two arms must already meet at one `sb` (read in the source). That is one store of a value picked in byte width:
  `p->step = p->step > 0 ? (s8) -p->rate : p->rate;`. An `s8` or `u8` local set in both arms, or an inline returning `s8`, gives the same bytes.
  Without the cast the arms are words and jump.c makes a default and an override of them (`bgtzl`): 1030. An `s16` or `s32` local: 1050, 800.
- **`subu $t2, $v1, $v0; mult $t2, $a0; ..; subu $t2, $v1, $v0`:** the tile counts are divided in place, `n = b - a; n /= 500;`, in all
  three switch arms: 175 as `n = (b - a) / 500`. Both differences first and then both divisions, or one count after the other, is the same.
- **Two pairs of saved registers exchanged (`$s1`/`$s4`, `$s5`/`$s6`), nothing else:** references that cross-jumping removes. The wrap test of the
  scroll is written in both arms (`if (kind != 13) { ..; time = f(); if (u >= max) u = 0; } else { ..; time = f(); if (u >= max) u = 0; }`): 75
  after the join. The cursor's store back, `*arg0 = gfx;`, ends both arms of the function's outer `if`: 50 once after it.

Tried and worse: the two arms in a `do { } while (0)` (1515, one site 895); a dead assignment behind them (no change).

Library: `block_tail_into_if_arms` made both tail edits already. New rules, decomp-repair #7569: `halfword_member_pair_word_locals_above_packets`
(940 -> 0), `byte_member_negated_or_plain_arms_cast_ternary` (310 -> 0), `integer_quotient_every_site_divided_in_place` (175 -> 0; one
statement at a time the greedy chain stopped at 125). With them `prove_chain.py` goes from the first typed compile to the match: 1545 -> 610 ->
300 -> 125 -> 50 -> 0. From m2c's draft to the typed source is on the repair list.

All figures are one function.
