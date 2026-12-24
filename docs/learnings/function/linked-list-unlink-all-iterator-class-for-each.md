---
title: Unlinking every list node: a for loop over an iterator record with an inline end()
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 19-instruction "unlink every node of a doubly linked list" leaf (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas
-meb -mcpu=VR4300 -mhard-float -mfp64`). The target keeps a 16-byte frame: the cursor at `0($sp)`, read back at the
top of each pass and again for the step, and the end value stored to `8($sp)` every pass (in the exit branch's delay
slot) but compared from a register. It is the for-each variant of
`linked-list-search-iterator-class-inline-contains.md`, without a container method:

```c
typedef struct { Node *node; char dummy[0]; } Iter;
static __inline__ Iter list_end(List *l) { return (Iter){ &l->head }; }
for (it.node = list->head.next; it.node != list_end(list).node; it.node = it.node->next) {
    Node *n = it.node;                      /* or an inline unlink(it.node) */
    n->next->prev = n->prev;
    n->prev->next = n->next;
}
```

The source change and the result (the app's judge): from the m2c draft (scalar stack slots in a `goto` loop, 1105)
to the form above, 0 at the first compile.

Failed experiments that would otherwise be repeated (isolated judge, the app's own):

- The unlink written as `it.node->next->prev = it.node->prev; ...` with no local and no helper: 280.
- `typedef struct { Node *node; } Iter;` without the zero-length member: 862.
- The end written in the loop test as `((Iter){ &list->head }).node` or a plain address, with no inline `end()`: 647.
- `it.node = list_begin(list).node` through a second inline, assigning the whole record (`it = list_begin(list)`):
  202, an extra slot and a 24-byte frame.

What is controlled evidence and what is one function: one function.
