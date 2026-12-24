---
title: address-named globals are members of the record beside them
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

A 101-instruction N64 callback, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The saved best (810) declared a named symbol as `extern char X[];` and also read two address-named globals that lie
at `X + 0x30` and `X + 0x34`. The target holds `&X` in one register and reads all of them from it
(`lui $v0; addiu $a0, $v0, %lo(X); lw 0x34($a0); lbu 0x30($a0); sb $s3, 0x30($a0)`).

- One record for `X` with those two members: 810 -> 10.
- Then the second read of a table at a constant offset written as `->e[idx]` like the first one, not as
  `*(s32 *)((idx * 4) + T + 0xC)`: 10 -> 0 (decomp-repair `m2c_scaled_field_record_element`). The byte sum gives
  `addu $s0, $s0, $v0`, the subscript `addu $v0, $v0, $s0`. That step alone on the draft: 810 -> 800.

A plain typed rewrite was 0 at its second compile: the record's address computed before the store through it
(`rec = &recs[..]; rec->field = v; f(table[i], rec, 1);`), so only the table pointer is read again after the store
(2640 with the index written out at both uses).

One function; the record step is a controlled before and after on the same source.
