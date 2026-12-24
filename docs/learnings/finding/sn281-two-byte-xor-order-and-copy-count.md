---
title: SN 2.8.1 xors a two-byte checksum high byte first, and the copy count comes before the source pointer
kind: finding
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

A 76-instruction N64 function: it xors a two-byte stack checksum with a random key, then copies the two bytes with a
`do { *dst++ = *src++; n -= 1; } while (n != -1);` loop. `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64` (the function's kept closer-attempt profile; its earlier profile scored 1410).

The source change, app judge: from the draft at 360, writing `buf[0] ^= key >> 8;` before `buf[1] ^= key;` scored 40
(the compiler's order of the two loads and stores then matched), and setting `n = 1;` before `src = buf;` gave 0 (the
count takes `$a3`, the pointer `$a2`). The count move alone was neutral (360).

Failed experiments: `while (n--)` with `n = 2` gives `bnez` on a copy (845); setting `src` and `n` before the call to
the random function scored 1074.

Controlled: the scores above. One function: that the order carries to other checksum writers.
