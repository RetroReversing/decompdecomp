---
title: One record for a handle table's neighbouring symbols, and the row's append index started at 0 in both arms (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An N64 racing game's high-score screen, 260 instructions, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g` (the project's
default has no `-g`; the matched neighbours have it). A ten-row loop writes 17 model handles a row. The loop's preheader
is `la $s7, SYM+4; li $s6, 0x66666667; addiu $s4, $s7, -4; la $s1, rows; move $s5, $s7`, and one table address inside the
loop is rebuilt in `$t4`. The saved best (1720, or 60 under `-g`) had pointer locals for the tables, a `volatile` row
table and a `do { } while (0)`, and only the order of `addiu $s4` and the magic number was left.

The source change, and the measured result before and after (scores, the judge used):

All under `-g`, `fast_judge.py`; the last confirmed by the app's exact trial.
1. Plain C, separate array externs per symbol, `rows[i][j++]`, the two first cells `rows[i][0]`/`[1]` and `j = 2`: 6450.
2. The symbols as one table, the lowest one a matched neighbour indexes from (a record with `digit[10]`, `dot`, `colon`,
   `icon[]` members; a plain `s32 T[]` with literal offsets is the same): 2477, the preheader in the target's order.
3. The append index started at 0 and used in both arms (`j = 0; if (i < 9) { rows[i][j++] = 0; rows[i][j++] = ...; } else
   { ... }`): **0**. The target only shows `li $s0, 2` in the branch's delay slot.

Step 3 with the separate externs is 4085, so both are needed.

Why: with one symbol cse makes `SYM` from the register holding `SYM+4`; with two symbols each is a constant of its own.
Constant subscripts leave `sym+offset(reg)` stores with a row offset of their own; variable ones let loop.c reduce every
row address into one register, although cse has folded them to 0 and 4 by the end.

Failed experiments that would otherwise be repeated:

A row pointer local (`row = rows[i];`) with the one table: 5127, and 4782 with the index from 0. A stepped row pointer
(`row += 17` or a record pointer `row++` in the `for` header): 7093 to 7248. Rows as records with an array member, constant
first cells: 6027.

What is controlled evidence and what is one function:

One function; each score is a single edit from the one before. Library: decomp-repair rule
`append_index_starts_at_zero_in_arms` (#5528) makes step 3. Step 2 changes externs, which no rule can: repair request
1798153441-5ea9.
