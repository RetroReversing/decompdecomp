---
title: flat word parameters stored to consecutive offsets are records passed by value
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 30-instruction leaf that fills a 0x3C-byte record from its arguments: `$a1`/`$a2` stored directly, then stack
words block-moved in groups (`lw $a3, $t0, $t1, $t2` then four `sw`; two `lw` then two `sw`), a byte at `0x40($sp)`
loaded first into `$v1`, `$a3` never read. The saved best had one `s32` parameter a word, each store inside
`do { } while (0)` fences and two `volatile` parameters (1543 after 23 attempts). Plain flat parameters score 3541:
GCC loads every stack word up front and saves `$s0`/`$s1`.

The source passed records by value and assigned them whole, `self->q0 = q0;`, with `typedef struct { s32 a, b, c, d; }
Quad;` and `typedef struct { s32 a, b; } Pair;`: parameters `(Entry *self, s32 x, s32 y, s32 unused, Quad q0, Pair p0,
Quad q1, Pair p1, u8 flag)`, returning `self`. Exact at the first compile (the app's judge).

Each run of consecutive `lw` from the stack followed by consecutive `sw` gives one record's size. The unread `$a3`
word stays a scalar parameter. This is one function; the block-move reading is how GCC copies any aggregate. No library
repair regroups integer parameters yet (`flat_double_params_struct_by_value` covers `f64` only).

Correction (2026-12-25): the unread `$a3` is no parameter. The two groups are records of three doubles, `Vec3d`, whose
8-byte alignment skips `$a3`; the leaf is exact with those types too, and its caller only fits them
(sn281-double-triple-records-by-value-skip-a3.md).
