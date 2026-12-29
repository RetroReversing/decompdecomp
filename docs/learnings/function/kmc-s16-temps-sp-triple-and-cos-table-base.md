---
title: Widening m2c s16 locals, collapsing 3-word sp scalars, and shared cos-table base dead reload slot (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 234-instruction N64 actor state update (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, own profile). The saved m2c draft started at 2275 with an `-0x48` frame (target `-0x50`), redundant `sll/sra 16` around a saved `s16` callee result, `lhu` instead of `lh` on a zero-tested halfword field load, two saved registers holding words from a 3-word stack vector buffer, one reordered `sb $zero` store before a trig table load, a missing second argument (`1`), and a `void` callee whose `$v0` m2c read via `unset_v0`.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py` and app judge):

| Step | Change | Score | Leave-one-out from 0 |
| --- | --- | ---: | ---: |
| baseline | m2c draft | 2275 | — |
| +explode | add missing 2nd argument (`1`) | 2115 | 160 |
| +spawn | return `void *` from callee, drop `unset_v0` | 1743 | 100 |
| +v0_2 | widen `s16` callee-result local to `s32` | 678 | 1405 |
| +s6 | widen `s16` halfword-field local to `s32` | 478 | 200 |
| +pos_arr | collapse `s32 sp18; sp1C; sp20;` to `s32 pos[3];` | 78 | 418 |
| +sb_sink | move `sb $zero` store after trig-table store | 18 | 60 |
| +cos_base | read both trig entries from the base symbol (`cos` + 0, `sin` at +2) as `s16[]` | 0 | 18 |

Why:

- An `s16` local holding an `s16` callee result keeps the unextended `$v0` in `$sN` and re-emits `sll 16; sra 16` at every use; widening it to `s32` sign-extends once at the call site.
- An `s16` local loaded from `M2C_FIELD(..., s16 *, off)` and only tested against zero gets narrowed to `lhu`; widening it to `s32` keeps `lh`.
- Three consecutive `s32 spXX` scalars allow GCC to keep the second and third words in saved registers across calls; declaring `s32 pos[3]` keeps all three in the stack buffer and loads them with `lw`.
- Reading both interleaved `cos` and `sin` entries through the earlier symbol (`cos` base, `sin` at `+2`) triggers GCC 2.7.2's dead-reload-slot behavior (see `byte-arithmetic-table-reads-leave-a-frame-hole.md`), adding the exact 8 bytes of empty frame needed for `-0x50` without padding or scaffolding. Using a `{ s16 cos; s16 sin; }` struct eliminates the slot and stays at 18 (`-0x48`).

Failed experiments that would otherwise be repeated:

- Compiler flags (`-msoft-float`, `-fno-expensive-optimizations`, `-G8`, `-mips2`, `-O3`, `-fno-strength-reduce`): all stayed at 18.
- `-g` / `-g2`: regressed 18 -> 317.
- Struct `{ s16 cos; s16 sin; }` array indexing: stayed at 18 (`-0x48`).
- Using the later (`sin`) symbol as base with `+2` for `cos`: wrong offset (300).
- `s32 pos[4]`, `double`, `long long`, or unused `s32 dummy`: stayed at 18 (`-0x48`).

Rules landed in `RetroReversing/decomp-repair#8046` (no Rust/pin bump needed):
- `m2c_s16_callee_result_local_s32`
- `m2c_s16_field_load_local_s32`
- `m2c_three_scalar_sp_to_array`

What is controlled evidence and what is one function:

All scores are from one function (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`); the dead reload slot mechanism matches the controlled evidence in `docs/learnings/finding/byte-arithmetic-table-reads-leave-a-frame-hole.md`.
