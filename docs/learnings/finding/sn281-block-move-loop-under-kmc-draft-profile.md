---
title: A 72-byte record copy loop saved under the KMC draft profile is one struct assignment under SN GCC 2.8.1
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A counted loop of three turns that stores two `u16` table entries, copies a 72-byte record from the previous slot of an
array (in the target a loop of four words a turn and an 8-byte tail), then steps a `u16` index and an `s32` counter. The
target keeps `$s0` in an 8-byte frame. Its saved C was an m2c draft under `gcc-2.7.2-kmc`, unfolded into word copies.

The source change, and the measured result before and after (scores, the judge used):

Plain C (`for`, `T[i] = T[i - 1];` on a record of 18 words, `u16` tables) is 0 at the first compile under sn-n64-281,
with `-mfp64` and with `-mfp32` (app judge). Under the function's KMC profile the same C is 2790; the saved best was 2530.

Failed experiments that would otherwise be repeated:

Under KMC: struct copy 2820, word, byte and end pointer loops 4230 to 4410 (earlier notes). `prove_chain` with all
families from the draft under sn-n64-281 went 4075 to 555 (two `word_block_copy` steps first) and was not exact.

What is controlled evidence and what is one function:

One function.
