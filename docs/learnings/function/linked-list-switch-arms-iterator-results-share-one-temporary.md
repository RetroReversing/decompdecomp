---
title: Iterator results compared in two switch cases share one named temporary
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 76-instruction list-menu event handler (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`): a `switch` whose two list cases step a cursor kept on the stack, the iterator class of
`linked-list-global-cursor-step-begin-postfix-decrement.md` (inline `list_begin`, `list_end`, postfix decrement).

The source change, and the measured result (the app's judge): the m2c draft scored 2088; the typed rewrite with the
iterator class scored 160 at its first compile, with a frame 8 bytes too large. One record declared beside the cursor
and assigned at the compare of both cases is 0:

```c
Iter cur, tmp;
if ((tmp = iter_dec(&cur)).node == list_begin(&m->head).node) iter_dec(&cur);   /* one case */
if (cur.node == (tmp = list_end(&m->head)).node) cur.node = list_begin(&m->head).node;   /* the other */
```

The sign in the target: the second case's end value reuses the stack slot of the first case's step result, while its
other temporary takes a new slot above all of the first case's.

Failed experiments that would otherwise be repeated:

- Only the first case's compare assigned: 162. Only the second's: 160.

What is controlled evidence and what is one function: one function. The change is the library rule
`iterator_compare_results_shared_temp`, checked on the C before the fix (its one child scores 0). The virtual call's
inline wrapper is not needed (the call written in the case is also 0).
