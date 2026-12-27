---
title: IDO keeps a scaled zero index derived from a halfword store
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A 28-instruction N64 overlay initializer loads a table pointer, masks zero to
16 bits with `andi`, shifts by five with `sll`, and adds the result to the
pointer with `addu`. It clears four halfwords in the same record and saves
the selected pointer. The active profile was
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The saved pointer copy scored 335. The neighboring initialization and consumer
confirmed the two fields as the table base and selected entry. A typed view
with a 32-byte entry and a direct base copy also scored 335. Reusing the result
of clearing the unsigned halfword selector as the index restored all three
arithmetic instructions. An early table pointer local kept the score at 50
with ten register differences.

The exact source stored the result of clearing the selector in an `s32`
local, then narrowed it to `u16` in the table access at the selected-pointer
store. Keeping the table access there lets IDO allocate the base load and add
to separate temporaries. The app verified linked-byte equality at score 0.

A literal zero subscript, a constant-zero local of several integer types, and
an explicit byte offset all folded away the arithmetic and scored 335. A
`u16` index with the late access scored 45. The typed base copy also scored
335 on IDO 7.1, 515 with `-g3`, and 1757 at `-O1`. The matched function
establishes the interaction between the stored value's type and where the
pointer is formed for this shape.
