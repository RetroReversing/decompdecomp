---
title: A model loader's nested record walks: rows subscripted, results into pointers, the vertex address in a pointer local
kind: function
compiler: IDO 5.3 -O2 -mips2
evidence: verified
date: 2026-12-25
---

`parseModelCommChunk` (N64, 496 instructions): three nested counted loops read records of 8, 0x24 and 0x10 bytes from a
stream, search a material table and write display-list packets. Recorded as `ido-7.1`; the exact C is `ido-5.3 -O2
-mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul` (0; the same C is 11379 under 7.1). The sign was `sll $t6, $a0, 4;
or $a0, $t6, $zero` before an allocation. Scores are the isolated judge's; the app recorded the match at 0.

What each edit is worth, undone alone in the exact source:

| undone | score |
|---|---|
| the loop index a word, not `s16` | 3905 |
| the vertex's address in a pointer local before the packet (`v = &vtx[cmd & 0x3FFF];`), not inline in it | 3515 |
| the packet's command word stored before its address word | 1950 |
| the search written `for (l = 0; ..)` though `l` is already 0 there | 1685 |
| the triangle's three indices set after the packet's first store, not before it | 1580 |
| the allocator declared `void *`, not `s32` | 1205 |
| `(n << 4) \| lo` in the packet's byte field, not `(n * 16) \| lo` | 955 |
| the index zeroed after the loop body's first call, not before it | 265 |
| an array member passed as `&part->unk8`, not `part->unk8` | 56 |
| the packet's two stores on one source line | 20 |

From m2c's draft (19555 under 5.3), undone alone in a source exact but for its frame (76):

| shape | score |
|---|---|
| float constant read from its extern in the loop, not a literal | 11516 |
| colour channels from the frame words (`spD0 >> 24`), not from the members just stored | 7631 |
| a string's address passed as a word (`(s32) &S`) to a word parameter | 2327 |
| the stepped count without its temporary | 919 |

Records without knowing their members: `typedef union { u8 b[K]; u16 h[K / 2]; s32 w[K / 4]; f32 f[K / 4]; } Row;
Row *base;` with `base[i].b[4]` and `base[i].w[0]` scored the same as the typed record here (76 and 76). Reading the same
rows through a cast of an untyped base was worse (2338, 2697 and 4016 for the three walks).

Not known from the bytes: the names of the size locals that fill frame words no instruction uses (`partsSize`,
`statesSize`, `dlSize`, `mtxSize`). They are guesses; other word-sized locals there should do as well.

One function is the evidence; the scores say what each shape costs, not which compiler pass is responsible. decomp-repair's
`m2c_walk_cursors_as_row_subscripts` and the rules its description names take the draft to 0, once the float literal is
written by hand and in a staged order (a greedy search from the draft stops at 7727).
