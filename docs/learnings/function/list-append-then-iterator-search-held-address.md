---
title: A list append then a search: the insert's slot records live in their own inline, and the searched address is held in a local (2136 -> 80 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 90-instruction N64 routine (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that makes a
few calls, appends a node to a list, searches the list for a second global node and unlinks it. The target's frame is
0x58: six two-word slots at 0x18..0x40 around the insert, and the search's cursor and end value reusing 0x18 and 0x20.

The source change, measured with the app's judge (the permuter's best 2136):

- The insert with its six `{ void *p; s32 pad; }` slots inside its own `static __inline__ push_back`, and the search as
  an inline `contains()` over a one-pointer iterator class (see
  `linked-list-search-iterator-class-inline-contains.md`): 80 at the first compile. The five rows left are the second
  node's address built after the two slot loads instead of before them.
- `node = &D; contains(head, node)`: 0. `contains(head, ({ __typeof__(&D) a = &D; a; }))` is also 0 (decomp-repair
  rule `if_call_symbol_address_held`).

Failed experiments that would otherwise be repeated:

- The slots as plain locals of the function: 116, a 0x68 frame (the iterator gets slots of its own). The slots in a
  bare block: 94 to 116. The inline is what lets the search reuse them.
- The inline `push_back` returning the iterator: 1055. The two slot copies after the call in the other order: 100.

What is controlled evidence and what is one function: one function.
