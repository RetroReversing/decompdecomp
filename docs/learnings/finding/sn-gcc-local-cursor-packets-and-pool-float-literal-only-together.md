---
title: sn gcc local cursor packets and pool float literal only together
kind: finding
compiler: sn-n64-281 (-mfp32)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 163-instruction display-list builder, sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`
(the target uses only even float registers). Its saved best took every packet pointer first from a local cursor,
stored the words later, and read a rodata float as an `extern f32`.

The source change, and the measured result before and after (scores, the judge used):
One block per command (`{ Gfx *g = cur++; g->w0 = a; g->w1 = b; }`) on the local cursor, the cursor published once
at the end, and the rodata value (read from the ROM) written as a `4.0f` literal. Under `-mfp32` with the app's
judge: saved source 1545; the literal alone 1815; the blocks alone 1895; blocks then `float_literal_global` 0.
Under the function's old `-mfp64` profile the saved source scored 1875.

Failed experiments that would otherwise be repeated:
Each step alone scores worse than the start, so a greedy chain takes neither. `gbi_block_cursor`,
`gbi_post_increment`, `gbi_macro_commands`, `global_command_run` and `gfx_packet_postinc_cursor` with `--combine 8`
made no improving child from the saved source.

What is controlled evidence and what is one function:
The four scores are controlled, one function.
