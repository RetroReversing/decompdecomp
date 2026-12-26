---
title: Writing every raw pool read as its literal, and nothing else, was exact for ten open functions of one game; a double can need its neighbour's decimal
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 (some with -ffast-math)
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: an N64 game whose modules are linked without their KSEG0 bit, so
the target's float pool loads have no relocation and the saved bests read them by address, `*((f32 *) 0x216774)`. See
low-best-on-raw-pool-reads-hides-the-literal-form.md for how to read the words from the ROM.

The source change, and the measured result before and after: one script took the saved best of every open function, replaced each
`*(f32 *) 0xADDR` and `*(f64 *) 0xADDR` by the ROM's value as a literal, all in one step, and judged it. 145 bests held such reads. Ten were
byte-identical with no other edit, from saved scores of 20, 30, 50, 55, 60, 70, 90, 170, 260 and 390 (48 to 214 instructions).
Three are matches in the app (20, 30 and 50 -> 0); the others are exact in the isolated judge, the app's own. The saved score did not say which
would be: 20 to 45 were often still wrong as literals, and 390 was exact. So do this step before reading any register row.

Two more had every instruction right and still scored 600 and 4200, all of it the judge's 300 a literal; the message under the score named the
cause:

- `your data for D_00218300 differs`: a jump table, the case labels were wrong (score-one-is-wrong-case-labels.md). Relabelled: 0.
- `your data for D_001029D8 differs from the ROM: yours 3e 21 ee d8 e0 00 00 02, ROM 3e 21 ee d8 e0 00 00 01`: SN's compiler read the shortest
  decimal of the ROM's double, `2.0876755879584156e-09`, as the next double up. Three of the 14 constants in a cosine polynomial were off by one
  bit that way. Written as the decimal of the double one step away on the other side (`2.0876755879584152e-09`), each was right: 0.

With the literals in, a search's stand-ins may no longer be needed: two `*(volatile T *)&p->member` accesses in one of the ten came out and it
stayed exact. A read can also be spelled as a member behind a pad, `((struct { char pad[0x2008]; volatile f32 value; } *) 0x100000)->value`
(here `3.4028235e+38f`, FLT_MAX): it is the same pool read.

Failed experiments that would otherwise be repeated: stripping the `do { } while (0)` fences or the loop's literal-holding local from the 30 -> 0
function costs 410 (the literals' charge taken off), so check the plain literal form first and leave the rest of the best alone.

Library: on the repair list as 1798245714-3e5e, 1798246703-9dbb and 1798247601-c4bc (all reads in one child, the padded spelling, the neighbouring
decimal). Not a JSON rule: the value is in the ROM.

What is controlled evidence and what is one function: the ten are one game and one compiler. The one-bit miss is seen in the linked data of one
function; the compiler's conversion code was not read.
