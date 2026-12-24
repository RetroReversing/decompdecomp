---
title: A copied pair table read flat gives one pointer per column (KMC -O2 -g)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 385-instruction N64 billboard quad: two 8-word texture tables copied to the stack by struct assignment, then a
4-pass loop writing 4 vertices. `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` (the neighbours' profile; the
function's recorded one was `-O2`, 460 against 0 with `-g`).

With the tables as `s32 uv[4][2]` members read `uvA.uv[i][0]` and the vertex pointer stepped in the `for` header
(`i++, vtx++`), the score was 1900. The target steps one pointer per column (`sp + 0x14`, `sp + 0x34` beside the
stack base). Reading the tables flat, `uv[i * 2]` and `uv[i * 2 + 1]` (also as `(&uvA.uv[0][0])[i * 2]`), gave 305,
and moving `vtx++` to the body's last statement gave 0 (decomp-repair `pair_member_table_flat_subscript`, #5459,
then `for_header_steps_to_body`).

Failed: a two-field struct per row, `vtx[i]` subscripts (1985), stepping the input pointer too (2310 to 3865),
and reordering the colour stores (305 unchanged).

Controlled evidence: the judge scores above, one function.
