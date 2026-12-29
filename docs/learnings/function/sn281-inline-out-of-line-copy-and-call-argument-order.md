---
title: sn281 inline out of line copy and call argument order
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

Three South Park N64 heap, script and camera functions, each judged 0 by the app.

- A matched caller's `static inline` can be an open function itself (108 instructions, sn-n64-281 -G0 -mips3 -O2 -mgas
  -meb -mcpu=VR4300 -mhard-float -mfp32): the inline body as a standalone function, at its own constant addresses, was
  exact at the first compile (1647 -> 0). Look for inline bodies in look-alikes before rewriting a draft.
- A call `send(current(flag), k, key, (s16)p->v, (s16)p->w)` under sn-n64-281 -G0 -mips3 -O2 loaded the register
  argument before the stack one; the target had the other order. Both the call result and the last argument in locals
  fixed it (20 -> 0; the result local alone left 20). The callee's matched definition said `(void)`, but the target kept
  the flag in `$a0` up to the call: passing it was needed (decomp-repair rule
  `nested_call_result_and_last_argument_locals` covers the locals).
- The same function's profile was wrong (KMC GCC -O1): every KMC and SN 2.7.2 row stayed in the thousands or
  hundreds, sn-n64-281 was the only exact one.
- A heap resize (159 instructions, KMC-built sibling inlines `initNode`, `push`, `insertFree`): a typed rewrite from
  the siblings, then the end computed as `payload = p + 0x20; end = payload + size;` and the block end computed before
  the aligned address (930 -> 0; the split alone 925, the order alone 10).
