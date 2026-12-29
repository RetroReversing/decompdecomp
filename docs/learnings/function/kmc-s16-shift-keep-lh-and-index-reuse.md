---
title: KMC s16 right-shift keeps lh via << 16 >> (16+K), and reusing dest local for index sum closes final $v0/$v1 tie
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

`tarzan` `func_801F21A0` (auto-renamed `updateWobblingActor`, 58 instructions, `code_80240000_109C50`), compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`.
The target loads a signed halfword from a 4-byte-strided sine table and shifts it right by 3:

```asm
lw   $v0, %lo(wobblePhase)($v0)
lw   $v1, 0x4c($s0)
sll  $v0, $v0, 5
addu $v1, $v0, $v1
andi $v0, $v1, 0xfff
sll  $v0, $v0, 2
lui  $at, %hi(angleSinTable)
addu $at, $at, $v0
lh   $v0, %lo(angleSinTable)($at)
sra  $v1, $v0, 3
```

The saved best (score 490) had m2c's `extern char angleSinTable[];` with `(s16) *(angleSinTable + ...) >> 3` (emitting `lbu; sll 0x18; sra 0x1b`). Typing it `extern s16 angleSinTable[];` with `*(s16 *)((u8 *)angleSinTable + ...) >> 3` still scored 490 because `mips.md`'s `extendhisi2` forces the `MEM` into a `reg:HI` (`lhu`) and emits `sll 16; sra 16`, and `cse.c` merges `sra 16; sra 3` into `sra 19` before `combine.c` can match `extendhisi2_internal` (`lh`).

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` and verified with `compile_and_diff` (score 0):

1. Changing `*(s16 *)(...) >> 3` to `(*(s16 *)(...) << 16) >> 19` (or `s16_shift_keep_lh`'s `((*(s16 *)(...) << 16) >> 16) >> 3`): **490 -> 45** (`lh $v0; sra $v0, $v0, 3`, 9 `$v0`/`$v1` register rows left).
2. Swapping the `!=` operands `(temp_v0 & 0x800) != (temp_v1 & 0x800)` -> `(temp_v1 & 0x800) != (temp_v0 & 0x800)`: **45 -> 40**.
3. `shift_pair_statements` (split `<< 16` and `>> 19`): **40 -> 15**.
4. `memory_equality_operand_swap`: **15 -> 10** (only `addu $v1, $v0, $v1; andi $v0, $v1, 0xfff` remained).
5. Reusing `temp_v1` for the index sum before the load (`temp_v1 = (wobblePhase << 5) + *(s32 *)((u8 *)arg0 + 0x4C); temp_v1 = *(s16 *)((u8 *)angleSinTable + ((temp_v1 & 0xFFF) * 4)) << 16; temp_v1 = temp_v1 >> 19;`): **10 -> 0**. Verified that `table_index_sum_reuses_dest_local` also reaches **45 -> 0** directly from both `cand_match.c` and `s16_shift_keep_lh`'s `double_shift.c` output (with no `do {} while (0)` or `volatile` scaffolding).

Failed experiments that would otherwise be repeated:

- Declaring `angleSinTable` as `s16[]`, `s16[][2]`, `struct { s16 s; s16 c; }[]`, `u16[]`, or `u32[]` with plain `>> 3`: all **490** (`lhu; sll 16; sra 19`).
- `t / 8`: **245** (emits `lh; bltzl; addiu 7; sra 3`).
- `volatile s16` table cast: **795**.
- `s16` bitfields: **640** / **390** (wrong instruction shape).
- Flags `-fno-cse-follow-jumps`, `-fno-expensive-optimizations`, `-fno-force-mem`, `-fno-peephole`, `-fno-defer-pop`, `-funroll-loops`, `-fomit-frame-pointer`, `-mips2`, `-O3`: all **490**; `-O1`: **630**; `-g`: **650**.
- Other toolchains (`gcc-2.8.1-pm`, `gcc-2.95.1-n64`, `gcc-egcs-2.91.66`, `sn-n64-272-0001/0004/0006/970404`, `sn-n64-281`): all >= **490**.
- At score 10, `local_idx_fence` (`do {} while (0)` on `arg0->0x4C`): **220**; `swap_plus`: **30**; `reuse_tv0_sum`: **335**.

What is controlled evidence and what is one function:

- Controlled snippet test (`void f(short *p, int *o)`) confirmed `((p[0] << 16) >> 19)` produces `lh; sra 3` on `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, while plain `p[0] >> 3` emits `lhu; sll 16; sra 19` on GCC 2.7.2/2.8.1/2.95.1/EGCS/SN272/SN281.
- The `table_index_sum_reuses_dest_local` rule (`RetroReversing/decomp-repair#7972`) is verified on one function (`func_801F21A0` / `updateWobblingActor`).
- Related existing rule: `s16_shift_keep_lh` (`RetroReversing/decomp-repair#7967`), which already takes `*(s16 *)(...) >> 3` from **490 -> 45** on this function.
- `search_rom` also found `lh $v0, 0x0($v1); sra $v0, $v0, 3` in open sibling `func_801F2AF0` in the same unit (`code_80240000_109C50`).
