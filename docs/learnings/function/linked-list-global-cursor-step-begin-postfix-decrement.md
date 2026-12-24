---
title: Stepping a global list cursor: a one-pointer iterator class with inline begin() and postfix decrement
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 68-instruction "scroll up" handler of a list menu (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64`). A global holds the selected node of a circular doubly linked list whose sentinel
is a member of the menu. The target keeps the cursor at `0x10($sp)` and writes a new 8-byte slot (`0x18` to `0x30`)
for every temporary iterator, many of them never read back. That is the iterator class of
`linked-list-search-iterator-class-inline-contains.md` with these inline methods:

```c
typedef struct { struct Node *node; char dummy[0]; } Iter;
typedef struct Node { Iter next; Iter prev; } Node;
static __inline__ Iter list_begin(Node *l) { return l->next; }
static __inline__ Iter iter_dec(Iter *i) { Node *n = i->node; i->node = n->prev.node; return (Iter){ n }; }
...
Iter cur;
busy = 1;
cur = gSelected;                                     /* extern Iter gSelected; */
...
if (cur.node == list_begin(&menu->head).node) { } else { iter_dec(&cur); }
...
if (iter_dec(&cur).node == list_begin(&menu->head).node) iter_dec(&cur);   /* step over the sentinel */
```

The source change, and the measured result (the app's judge): typed records with `list_begin` returning
`(Iter){ l->next }` and `Iter cur = gSelected;` in the declaration scored 900. Returning the stored member as a copy
(`return l->next;` with the links typed as `Iter`, or `return *(Iter *)&l->next;`) 490; only moving the initialiser
after the constant store 410; both together 0.

Failed experiments that would otherwise be repeated:

- `return (Iter){ l->next };` writes the value to a second slot (one extra `sw` per call of `begin`).
- `Iter r; r.node = l->next; return r;` 690 with the initialiser still in the declaration.
- An inline `iter_eq(a, b)` around the comparison: 702 and 822.

What is controlled evidence and what is one function: one function. The two source changes are the library rules
`wrapper_helper_return_stored_member` and `declaration_initializer_after_constant_store`, each checked on the C
before the fix.
