---
title: A linked-list membership test written as a one-pointer iterator class inside an inline contains()
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 17-instruction membership test of an intrusive singly linked list (an N64 game, `sn-n64-281 -G0 -mips3 -O2
-mgas -meb -mcpu=VR4300 -mhard-float -mfp64`). The target keeps a 16-byte frame: the cursor at `0($sp)`, stored and
read back at the top of each pass; the end value stored to `8($sp)` every pass but compared from a register; the old
node stored to the same `8($sp)` as the cursor advances; and the answer in `$a0` (`li 1` before the loop, `move
$a0,$zero` when the walk ends). That is a C++ container's iterator class compiled through inline methods, written in
C:

```c
typedef struct { Node *node; char dummy[0]; } Iter;   /* BLKmode: the iterator lives in memory */
static __inline__ Iter list_end(List *l) { return (Iter){ &l->head }; }
static __inline__ Iter iter_inc(Iter *i) { Node *n = i->node; i->node = n->next; return (Iter){ n }; }
static __inline__ s32 contains(List *list, Node *node) {
    Iter it, tmp;
    for (it.node = list->head.next; it.node != (tmp = list_end(list)).node; tmp = iter_inc(&it))
        if (it.node == node) return 1;
    return 0;
}
```

The source change, and the measured result (the app's judge): the saved best (fences, a `goto` loop, m2c's slots)
scored 892; a plain pointer walk 2235; the form above 0.

Failed experiments that would otherwise be repeated:

- `typedef struct { Node *node; } Iter;` (register mode): the slots vanish (1376-2235). `__attribute__((aligned(8)))`
  gives 1540. The zero-length array member is what makes it a memory aggregate.
- The same loop written directly in the function, not in an inline `contains`: 435 (the answer and the end value take
  each other's registers).
- Discarding the increment's result (`iter_inc(&it);`) or not assigning the end value to `tmp`: 3 (the two temporaries
  get separate slots, a 24-byte frame). Both assigned to the one `tmp` share `8($sp)`.

What is controlled evidence and what is one function: one function. Other list walks of the same game show the same
stored-and-reloaded cursor at `0($sp)` with a second slot at `8($sp)`, so try this class form there first
(hypothesis, not measured).
