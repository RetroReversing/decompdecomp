---
title: The first temporaries of a store run say where a parameter and its literals were stored, and a vector is set x, y, z (IDO -O2)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 vehicle set-up (355 instructions, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`): about seventy field
stores, two `switch`es with jump tables of 17 and 11 entries, nine virtual calls on objects embedded in the vehicle
(`lh; lw $t9; addu; jalr`). Its assertion string names a `.C` file, yet the source is C to the compiler: `ido-7.1-ncc` tests every label
with `beq` (18319 for the same source written as classes). Exact under both `ido-7.1` and `ido-5.3`.

The source change, and the measured result before and after (scores, the judge used):

The app's saved best was 11169. Written by hand from the target with a typed record, the first compile was 4013. Isolated
judge, each on top of the one before; the last is exact in the app too:

- One local for every vtable pointer and one for the divisor the target holds in `$f0`: 4013 -> 3288.
- The two parts' positions stored x, y, z, where the target shows y, z, x (the shared y and z come first in the literal
  pool, and as1 stores them first): 3288 -> 1848. Of the 39 orders tried for the two parts the next best was x, z, y for the first (1968).
- `veh->isPlayer = isPlayer;` and the three literal stores (`9.0f`, `400.0f`, `1200.0f`) moved from the end of the zero stores to
  just after the fourth store: 1848 -> 19. The sign: the parameter is loaded into the first temporary (`lbu $t7`), before
  the constants 2, 5 and 1 take `$t8`, `$t9` and `$t0`, and the literals are in `$f4`, `$f6`, `$f8`; as1 only stores them last.
- `veh->b = 1.0f; veh->b += veh->a;` for `veh->b = 1.0f + veh->a;`: 19 -> 9. The literal then takes the lower temporary.
- Five declared locals (x, y and z of a part's position beside the two above) for the frame's five words: 9 -> 0.

A second case, a craft set-up of the same game (515 instructions, a `switch` of ten cases, five such pairs of positions, thirteen virtual calls):
written from the target with a typed record, the vectors x, y, z and every zero argument `0.0f` behind an `f32` prototype, it was exact at the
first compile, under `ido-7.1` and `ido-5.3` alike. From m2c's draft (14355) the library stopped at 2400 with only the order of the five
pairs left; x, y, z gave 0, with the shared y and z as literals or in two locals, the table pointer loaded between the two vectors or after
them, and m2c's temporaries kept, folded or written in place. In its draft the table load stood between the two vectors, which decomp-repair PR 5861
now takes: 14355 -> 3465 -> 245 -> 120 -> 45 -> 0 in one `prove_chain.py` run.

Failed experiments that would otherwise be repeated:

- `1.0f + a` with a cast on either operand, `a + 1.0f`, `1 + a`, and a local holding 1.0f: all the same two register rows (19).
- The byte sum in a `u8` local before its conversion: 790.
- The position stores all on one line, or a line for each part: no change (4013).
- A named local for the embedded object's address does not move its spill slot: only the count of locals does.

What is controlled evidence and what is one function:

One function's match; the numbers are controlled for it only. No scaffolding. In m2c's form of the same C, virtual calls typed
as returning a word kept the vtable pointer out of `$v0` (282 -> 122 with `void`), and two `u8` members read through casts are
loaded last first, so the sum had to be written the other way round. decomp-repair PR 5855 takes m2c's
draft 14834 -> 0 in one `prove_chain.py` run with no hand step.
