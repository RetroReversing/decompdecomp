---
title: IDO 5.3 shares a pointer register when the first member update uses the later reload local
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A MIPS caller publishes a global state pointer's child and decrements a word in
the state. It then reloads the state into a local to read the word, with a
further reload on the path that calls an event handler.

In a controlled app judge comparison, assigning the existing local before the
publication and using it for the first two member accesses moved the score from
72 to 2. The reload after those accesses remained in place, as did the reload
after the event and callback store.

```c
current = state;
published = current->child;
current->ticks -= step;
current = state;
ticks = current->ticks;
```

All 14 register differences disappeared. The target and candidate use the
same register for the initial state pointer and its reloads, and the other
register serves a subsequent selector. The remaining two rows adjust the
stack pointer. The candidate sizes its formatting buffer to fit every
formatted output in the supported range.

A separate local for the address of the global worsened scheduling and
relocation forms. Assigning the state local again immediately before the
callback store also worsened allocation. Changing the local declaration order
left the score at 72. The comparison covers one function and one compiler
profile.
