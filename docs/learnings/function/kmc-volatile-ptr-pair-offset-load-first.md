---
title: KMC GCC 2.7.2: volatile pointer pair offset load ordered before base load
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

# KMC GCC 2.7.2: volatile pointer pair offset load ordered before base load

- Compiler: `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`
- Evidence: one matched N64 function (`tarzan` `func_801F9CE4` / `updateTrackSpawner`, 96 insns; sibling `initActorOnTrackPath` already matched with the same shape, `markTrackPathEnds` with the `mem/s` struct-cast shape)
- Rule: `volatile_ptr_pair_offset_load_first` (`RetroReversing/decomp-repair#8017`)

## Symptom

After `extern_ptr_double_load_volatile` (`decomp-repair#8005`) turns a back-to-back double-loaded global pointer into `extern s32 * volatile G;`, an expression adding the base element address and an offset read from the same volatile global:

```c
node = (u8 *)&trackPathTable[trackIdx + 1]
    + trackPathTable[func_80004624(entry->trackId) + 1]
    + (entry->nodeIdx * 0x1C + 0x30);
```

produces 6 differing rows (score 80): `addiu $s0, $s0, 4` is emitted after both `lui`/`lw` pairs, and the base load (`$v1`, for `trackIdx`) precedes the offset load (`$a0`, for the second call).

## Compiler cause

Confirmed in `sched.c` (`read_dependence`, line 807) and the `combine`/`sched` RTL dumps: both reads are `mem/v:SI (symbol_ref "G")`, so `read_dependence` returns true and `sched` inserts `REG_DEP_ANTI` from the first volatile read (`$v1`) to the second (`$a0`). The scheduler cannot move the deeper offset-load chain ahead of the base load.

## Source fixes (measured)

- Starting saved best (`d7a96560767dbeb521fa`, stale symbols and missing loop increment `var_s4++`): `1580`
- Clean typed rewrite (`v1.c`, `extern s32 * volatile trackPathTable;`): `80`
- Stage `idx2`, `off`, `t1`, `t2` in a block and read `t1` for the offset and `t2` for the base (`exact_init_actor_exact.c` and rule child): `0`
  ```c
  {
      s32 idx2 = func_80004624(entry->trackId);
      s32 off = trackIdx * 4 + 4;
      s32 *t1 = trackPathTable;
      s32 *t2 = trackPathTable;
      node = (u8 *)t2 + off + t1[idx2 + 1] + (entry->nodeIdx * 0x1C + 0x30);
  }
  ```
- Controlled contrast (`t1` and `t2` swapped in the sum): `80`
- Dropping `off` (keeping `idx2`, `t1`, `t2`): `120`
- Dropping `idx2` (keeping `off`, `t1`, `t2`): `1453`
- Dropping both `idx2` and `off` (only `t1`, `t2`): `1748`
- Non-volatile `Rec_base`/`Rec_item1` struct-cast shape from `markTrackPathEnds` (`extern s32 *trackPathTable[];`): also `0` (emits `mem/s:SI` instead of `mem/v:SI`, removing `REG_DEP_ANTI` so `sched` moves `addiu $s0, $s0, 4` and the offset load `$a0` ahead of `$v1`)

## Failed experiments

- Commuting operands in the single expression (`(s32)G[call + 1] + (s8 *)&G[idx + 1]`): `80` or `945`
- Single-load non-volatile `extern s32 *G;`: `275` (CSE merges both loads)
- Volatile cast `*(s32 * volatile *)&G`: `255` (places `addiu $s0, 4` and `$a0` before `$v1`, but keeps `addiu %lo` instead of folded `lw %lo`)
