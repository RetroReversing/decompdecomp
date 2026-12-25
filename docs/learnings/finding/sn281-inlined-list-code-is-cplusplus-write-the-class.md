---
title: Inlined list code that spreads one pointer over six frame slots is C++, and a C++ candidate with the list class matches it without scaffolding
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 189-instruction N64 screen set-up (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): it
looks for two global nodes in a list and unlinks them, resets a dozen objects, then appends a third global node. The
target's append writes one pointer to six slots 8 bytes apart, most never read, and holds it in two registers:

    addiu $a1, $sp, 0x50      # before `if (item == NULL)`'s branch is taken, in its delay slot
    lui/addiu $s0, G
    sw    $s0, 0x30($sp)
    move  $a0, $s0
    sw    ($s5 + 8), 0x50($sp)
    sw    $a0, 0x48($sp);  jal insert;  sw $a0, 0x40($sp)
    0x38 = 0x40; 0x28 = 0x30

**The app compiles a candidate as C++ when it is not valid C** (a toolchain with `cplusplus = true`, here with the
`sn-n64-cxx` pack), so the original's class can be written as it was. No setting is needed: put the function and every
extern in `extern "C" { }`, with `(...)` prototypes for the callees. This is exact:

```cpp
struct Iter { Node *node; Iter(Node *n) : node(n) {} Iter(const Iter &o) : node(o.node) {}
    Iter operator++(int) { Node *n = node; node = n->next; return Iter(n); } };
struct List { s32 a, b; Node head;
    Iter begin() { return Iter(head.next); }
    Iter end() { return Iter(&head); }
    s32 contains(Obj *x) { for (Iter i = begin(); i.node != end().node; i++) if (i.node == x) return 1; return 0; }
    Iter link(Iter x, Iter pos) { listInsertAfter(x.node, &pos); return x; }
    static Iter make(const Iter &x) { return Iter(x.node); }
    Iter insert(Node *n) { return link(make(Iter(n)), end()); }
    Iter add(Obj &x) { Iter r(&x); insert(r.node); return r; }
    void push_back(Obj &x) { add(x); } };
```

The same class, unchanged, gave a second function of the game (a 41-instruction screen start, already matched from C with
slot arrays) at 0 on its first compile. 18 of the game's 26 calls of the insert (24 functions) have exactly these
slot offsets from each other, so start there with this class before any array of slot records.

Measured (the app's judge; the C++ rows use the same class for the searches):

| append | score |
| --- | --- |
| saved best, m2c's scalar slots with fences | 4812 |
| C, six two-word records in a block | 400 |
| C, the same with a one-shot loop round the first store | 280 |
| C++, `insert(end(), x)` returning an iterator the caller drops | 1067 |
| C++, `push_back` returning its own iterator too | 404 |
| C++, the item passed by value and copied through `Iter(x.node)` | 43 |
| C++, `push_back` as a `void` method over `add` (the unused result's slot no longer reuses the search's) | 2 |
| C++, `link` returning its parameter, built from a temporary | 0 |

What each part does:

- The copy constructor makes the class live in memory with 8-byte slots. Without it the slots are 4 bytes apart and the
  same six variants scored 2922 to 3162.
- Reading the node back out of an iterator (`r.node`, `x.node`) is what leaves the second register: the C forms keep one
  pseudo for the address, and need a one-shot loop and equal arms to split it
  (`address-copied-between-registers-needs-cross-block-variable.md`). In C++ the position's address also comes first with no
  scaffolding.
- The order of the slots is the order in which the nested inline calls make their temporaries: when only two stores are
  exchanged, change which method makes the copy (`return x` against a local `t`), not the statements.

Failed experiments that would otherwise be repeated: in C, inline helpers taking the slot array, statement expressions
and by-pointer constructors all compile to the same 400; an `if`/`else` with equal arms gives the early address but makes
the label forget the constants held in saved registers (1167).

Two functions are the evidence. From m2c's draft the library now gives the C form of both parts
(`m2c_list_search_iterator_contains`, 8184 to 6366, and `m2c_list_insert_iterator_slots`, then 5595); writing the
C++ class is on the repair list.
