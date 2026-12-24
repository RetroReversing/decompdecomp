---
title: SN GCC 2.8.1 keeps a list walk's cursors in the frame when each is an 8-byte record
kind: function
compiler: SN GCC 2.8.1 (-G0 -mips3 -O2 -mfp64)
evidence: verified
date: 2026-12-24
---

A linked-list "is this node in the list, then unlink it" function (42 instructions) in an N64 game. The target stores
the loop's cursor to 0x10($sp) and reads it straight back, and stores a second cursor (the end, then the previous
node) to 0x18($sp), in a 0x30 frame. Flags: `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change (app judge): declare both cursors as `typedef struct { Node *node; s32 unused; } Iter;` locals. An
8-byte record with 4-byte alignment stays in memory and takes its own 8-byte slot. In the loop, step the cursor
first and store the old node into the second record after it (`it.node = n->next; tmp.node = n;`), with `n` read
from `it.node`. Exact on the first such compile after the order was fixed; with `tmp.node = n;` before the step it
scored 305 (end pointer and found flag in each other's registers).

From the saved m2c-search source (630): the same record on m2c's `spXX` locals 473, fences stripped 138, the unused
64-bit locals dropped 130, a `(s8 *)arg0 + 0` block alias written back 30, one fence on the end pointer 0. The record
and the alias steps are decomp-repair rules `m2c_stack_slot_record` and `zero_offset_alias_inline`.

Failed experiments: `volatile` pointer locals (1049: the stores cannot fill the branch delay slot, and the two slots
are 4 apart); a one-member record (1143: kept in a register); two-element arrays give the same code as the record.
Inline iterator helpers taking the records' addresses (1398) materialise the addresses.

One function; the slot spacing and the memory residence are what the compiles showed, not read from compiler source.
