---
title: Scrolling a list cursor down: a member before a call in a test's sum is a local of its own
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 77-instruction "scroll down" handler of a list menu (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64`), the mirror of
`linked-list-global-cursor-step-begin-postfix-decrement.md`: the same iterator class (`Iter cur = global;`, inline
`list_begin()` returning the stored member, `list_end()` returning `(Iter){ l }`, a postfix decrement helper) and the
same virtual call through `{s16 delta; fn}` in an inline function.

The source change and the results (the app's judge), from the typed rewrite of the m2c draft (saved best 3089):

- `if (m->top + numVisible(m) < m->count)` scored 230: GCC expands the call first, so `top` and `count` are both read
  after it. The target loads `top` into a saved register before the `jal`: `s32 top = m->top;
  if (top + numVisible(m) < m->count)` is 0 (declared in a block or at the top of the function alike).
- `cur = list_begin(&m->head);` scored 111 (one temporary slot missing); `cur.node = list_begin(&m->head).node;` is 0.

Failed experiments that would otherwise be repeated:

- The local typed `s16`, the member's own type: 400. `__typeof__` of the member is therefore no substitute.
- A discarded postfix increment helper for the step down (`iter_inc(&cur);`): 410 or worse, it writes a temporary the
  target does not have; the step is `cur.node = cur.node->next.node;`.
- `begin` returning `(Iter){ l->next.node }`: 410 (the compound literal also clears the dummy member).
- `m->count > m->top + numVisible(m)` with the member local: 543.

What is controlled evidence and what is one function: one function. The two changes are the library rules
`sum_left_member_before_call` and `iterator_record_member_assign_from_helper`, each checked on the C before the fix.
