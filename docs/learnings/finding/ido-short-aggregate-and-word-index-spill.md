---
title: IDO 5.3 allocates narrow table copies and a live word index by declaration order
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
families: [priority_tie_declaration_order]
---

Two small constant records were copied with `lhu` and `sh`, then indexed
with `lbu`. The second index was computed before a call and kept in a
word stack slot across it. The original draft modeled the second two-byte
record as an uninitialized byte in a larger stack buffer.

Modeling both sources as two-byte records preserved their halfword copies
and byte accesses. The source also needed to keep the repeated text-row
references direct. Removing the saved row and player pointer locals
together reduced the frame from `0x48` to the target's `0x40` and put both
two-byte records in their native homes. Removing either local alone left
a score of 154 or 156. The combined edit left a score of 2.

At 2, the only differences were `sw` and `lw` for the live word index. They
used `0x30($sp)` while the target used `0x34($sp)`. Moving the declaration
of that index ahead of another plain `s32` index corrected both offsets
without changing the frame size or any other instruction. Declaring it
after both other word locals retained score 2. The judge accepted all 137
instructions at score 0, and the existing `priority_tie_declaration_order`
repair produced the byte-identical accepted source from the score-2 candidate.

The declaration change isolates a stack allocation effect in one IDO 5.3
function. The earlier record and ABI choices depend on the target's data
and call sites. Check the native halfword copy and the producer's valid byte
index before applying the table representation to another function.
