---
title: an array member of a global record element read through the table again adds the offset to base+member (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a setup function fills one element of a
global array of 0x88-byte records through a pointer `rec = &R[i]` and stores, among the other fields, the address of
an array member of that same element. The target computes `R + 0x68` in the base's register and adds the element's
byte offset to it (`addiu $a1,$a1,0x68; addu $a0,$a0,$a1`), not `addiu` off the element pointer.

The source change, and the measured result before and after (scores, the judge used): `rec->field = rec->member;`
scores 995; `rec->field = R[i].member;` (the element subscripted again) is exact, 0 (the app's judge).

Failed experiments that would otherwise be repeated: the pointer form with any statement order.

What is controlled evidence and what is one function: measured on one function; both spellings were judged with every
other line unchanged.
