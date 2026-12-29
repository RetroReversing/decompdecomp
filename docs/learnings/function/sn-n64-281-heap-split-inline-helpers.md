---
title: sn n64 281 heap block split with inline init and list helpers
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
evidence: observation
date: 2026-12-29
---

A 183-instruction heap splitter, `sn-n64-281` `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float` `-mfp64`. Saved best 585 (it assigned 0 to the pointer
parameter, so it was not a faithful program). A plain rewrite with `static inline` node-init and list-push helpers:

- the new node assigned to the old block's variable after the 32-byte copy, computed before the unlink in a local
  of its own (1010 to 40 once `offset` is taken from that local first);
- init helper parameters in the order `(node, extent, start)`: arguments load in parameter order (40 to 20);
- the neighbour pointer read back from the member just stored, `q->next = p->next; if (q->next) q->next->prev = q;`,
  after the extent is reduced (20 to 0); rule `link_neighbour_member_read_back`.

Not exact: adding the offset to the pointer parameter (3000 range). One function.
