---
title: struct shift next element is one induction variable only as pointer arithmetic
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A loop that shifts fixed-size records down one place (`for (i = k; i < 5; i++) slot[i] = slot[i+1];`, the record a
`u8` array of 0x94C bytes, so the copy is the `lwl`/`lwr` alignment-tested block copy of 16 bytes at a time plus a
12-byte tail). The target keeps one induction register (`addiu $a1, $a1, 0x94C`) and forms both addresses from it
(`addiu $a0, $a1, 0x1B3A`, `addiu $v1, $a1, 0x2486`).

- `p->slots[i] = p->slots[i + 1];` builds a second stepping register for the source (`addiu $t0, $v0, 0x94C`):
  945. A `SaveSlot *s = &p->slots[i]; s[0] = s[1];` local: 720.
- `p->slots[i] = *(p->slots + i + 1);`, `*(&p->slots[i] + 1)`, or the same on both sides: exact (0, app judge).

The library's `member_array_decay_index` already makes this child. What it does not do is turn a machine draft's
hand-copied loop (a `do`/`while` over `src`/`dst` pointers in 16-byte steps with a trailing tail) back into the
record assignment; that is a repair request.
