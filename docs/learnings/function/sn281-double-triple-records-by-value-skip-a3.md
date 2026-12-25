---
title: a call given twelve words of two globals and a stray fourth argument passes two records of three doubles by value (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

A 490-instruction N64 initialiser that makes fourteen camera objects, one call each. m2c drafts a call as seventeen
words: `f(&O, NULL, NULL, Q.unk10, P.unk0, .., P.unk14, Q.unk0, .., Q.unk14, 0x40)` (54917). The saved best kept that
form behind a shared pointer and `do { } while (0)` fences (40937).

The source passes two records by value: `f(&O, 0, 0, P, Q, 0x40)` with `typedef struct { f64 x, y, z; } Vec3d;` and the
parameters `(Camera *self, s32 active, s32 mode, Vec3d eye, Vec3d target, u8 flags)`. Exact at the first compile (the app's
judge), profile unchanged.

How to tell from the target:
- `lw $v1; lw $a3; lw $t0` from the global's address, then `sw 0x10/0x14/0x18($sp)`, twice a record: GCC's three-register
  block move. `$a3` is one of its scratch registers, so the "fourth argument" m2c shows is the last copy's leftover.
- The record starts at `0x10($sp)` with only three register arguments before it: it is 8-aligned, so it holds doubles (or
  64-bit integers) and `$a3` is skipped. A record of words would start in `$a3`.

A matched callee can carry the wrong types and still be exact. Here it was matched with word records and an `s32 unused`
fourth parameter (flat-word-parameters-are-records-by-value.md); with the types above it is exact too, and only those
fit the caller.

decomp-repair rule `double_triple_arguments_by_value` (#5645) does it from m2c's draft alone: 54917 -> 0, and 48031 -> 0 with
the words written as subscripts.
