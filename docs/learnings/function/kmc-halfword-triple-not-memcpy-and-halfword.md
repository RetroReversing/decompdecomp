---
title: KMC GCC 2.7.2 -O2: an `lh` between `lwr` and `swl` is a record of three halfwords, never a four-byte memcpy and a halfword
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 217-instruction N64 particle set-up that copies two vectors out of a template, `lwl; lwr; lh $v1; swl; swr; sh $v1`,
under the project's own flags (no profile change). The saved best had every other instruction right and spelled each
copy as `memcpy(d + 4, s + 0x40, 4); t = *(s16 *)(s + 0x44); *(s16 *)(d + 8) = t;`, whose tail is `lhu $v0` after the
`swr`.

The change: `*(Vec3s *)(d + 4) = *(Vec3s *)(s + 0x40);` with `typedef struct { s16 x, y, z; } Vec3s;`, both copies.
410 -> 0, accepted by the app's judge. GCC loads the whole record before it stores any of it, so the tail's load comes
between the word's halves.

Failed before it, each still 410 with the same rows: the halfword read inline in the store, an `s32` local for it, a
four-byte record in place of the `memcpy`. A four-byte local for the word was worse (820, a stack copy), and so were
other compilers and levels (sn-n64-281 1840, -O1 2760): the order is not a profile's.

The evidence is one function. decomp-repair's rule `halfword_triple_word_and_half_copy_record` takes this spelling since
its #8086, with the local or without (each 410 -> 0 in the isolated judge). The same copy left as a packed word and a
halfword is in kmc272-pad-record-copy-halfword-alignment.md.
