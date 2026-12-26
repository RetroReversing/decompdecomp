---
title: m2c artefacts that hide a plain record function: 2^32 added to a double, an s32 pair on a u16, vectors split in frame words (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 object functions (146, 179 and 141 instructions; saved bests 3161, 2291 and 3155) were each exact at the first
compile of a typed version written from the target. What the drafts had wrong, by symptom:

- `mtc1; cvt.d.w; bgezl; cvt.s.d; ldc1 %lo(D); add.d` where the double is `0x41F0000000000000`: an unsigned word compared with or added to a
  float. The member is `u32`; no constant and no double is in the source.
- `sqrt.s $fs0, $fa0; c.eq.s $fs0, $fs0; bc1t; jal` is one `sqrtf(x)`, with the prototype `f32 sqrtf(f32)` and nothing for the call after the
  test. The draft had no prototype and wrote the call out as well; an earlier note took the leftover `jal sqrtf` for a dead end.
- `lwc1; cvt.s.w; sub.s; trunc.w.s; sh` on a halfword record is `p->x -= o->pos.x;`: the compound assignment, no cast and no local.
- `lw; lw; lw; sw; sw; sw` to the frame, then `lwc1; add.s; swc1` on the same words: a vector local assigned from a member, then `v.x += ..`.
- A search loop whose skips are all `beql ..; addiu $s3, $s3, 1` to the loop's top is a `for` whose body is one nest of `if`s with a `break`
  at the full table. As m2c's `goto` loop GCC gives no loop weight, and two saved registers change places (235).

The library as it is today takes all three from the saved best to 0 by itself (`prove_chain --families all` with a cap of 1500 to 3000
variants instead of 400): rerun it on old saved bests before hand work.
