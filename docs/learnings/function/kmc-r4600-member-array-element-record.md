---
title: kmc r4600 counted member array loop needs -mcpu=r4600 and an element record
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -mcpu=r4600
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 39-instruction loop: `while (limit >= p->frame[i]) { f(p, i, p->frame[i], 1); p->frame[i]++; }`, `frame` an `s16`
array at offset 0x14, `i` and `limit` `s16` parameters. Flags above, for that function only.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. The profile without `-mcpu=r4600` stops at 120: `lh $a2, 0x14($s0)` stays in front of
`move $a1, $s2` before the call. With `-mcpu=r4600`: plain loop 70; `do { } while (0)` around the loop 5 (the three
saved registers come right, one `addu` has the offset first); the member declared as element records
(`typedef struct { s16 frame; } Lane; Lane lane[2];`, `p->lane[i].frame`) 0. Without the `do { } while (0)` the record
form is 70 again.

Failed experiments that would otherwise be repeated:

`p->frame[i]`, `((s16 *) p + i)[10]` and `*(i + p->frame)` all give the offset-first `addu` (5). Callee prototypes
with other integer widths changed nothing. `((__typeof__(p)) ((u8 *) p + (i << 1)))->frame[0]` is also exact, but the
byte form with `i * sizeof(p->frame[0])` is not (5).

What is controlled evidence and what is one function:

One function. The repair (a scalar member array rewritten as element records) is on the repair list.
