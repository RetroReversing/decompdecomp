---
title: A list-menu handler exact once the unread stack-slot copy and the two late stores are back
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 62-instruction list-menu event handler (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`): it unlinks a node, links a static node after a list head (an inlined push that leaves
stack-resident copies of the node pointer in five 8-byte slots), queues an object, and stores two flags.

The source change, and the measured result (the app's judge): the saved best (770) lacked the copy the target makes
from one slot to the slot at `0x10($sp)` in the delay slot of the next call (a two-parameter callee, so it is a
local and not a stack argument), and had the two flag stores after `return 0`, where they are dead. Adding the copy
(560 alone), moving the stores back before the last call (1010 alone) and writing them as members of a record on the
symbol the target's `lui/addiu` names (all three together) is 0.

A target store to `0x10($sp)` before a call to a callee with fewer than five arguments is a local, and a draft that
drops it loses a whole slot copy. Statements after an unconditional `return` in a saved best are a sign that a search
moved code where it emits nothing.

Failed experiments that would otherwise be repeated:

- A one-pointer iterator class (zero-length second member) with inline `end`, insert and push functions reaches only
  22-30: its temporaries land 4-byte aligned where the target's slots are 8 apart. A plain `int` pad or
  `aligned(8)` on the class changes how it is passed and is far worse.
- Typed `prev`/`next` members for the unlink reorder the loads; the same two stores through `void **` casts match.

What is controlled evidence and what is one function: one function. The repair is on the repair list
(1798121684-640c).
