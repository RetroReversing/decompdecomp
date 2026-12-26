---
title: IDO 5.3 forwards a typed inner record through its global pointer
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 45-instruction N64 state update decrements a timer and, when it
expires, copies an inner record pointer to a global. It sets bits in a
halfword on that record, calls a zero-argument library routine, and
updates the timer and the state's callback. Compiler profile
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The draft kept the inner pointer in a local and passed two guessed
arguments to the library routine. The target populated those registers
while accessing the two global pointer slots. The callee writes both
registers before consuming them.

The exact form uses typed record views for both global pointers, stores
the nested pointer directly to its global, and reads and writes the
flags through that global. IDO forwards the pointer value from the
preceding store. Declare the library call with a `void` parameter list
and call it without arguments.

| Variant | Judge score |
| --- | ---: |
| Saved draft | 95 |
| Correct the argument list alone | 640 |
| Correct arity and read the flags through the global on the right side of the untyped assignment | 30 |
| Correct arity and type both structures, keep the inner pointer local | 645 |
| Correct arity, type both structures, and use the global for the complete flag update | 0 |

All scores use the same compiler profile. An explicit address local
for either global worsened the variants that retained the inner pointer
local. The intermediate score-30 candidate bypassed the local for the
read only. The exact form uses the same typed global for both sides of
the flag update.

A sibling function with a different mask and callback independently
matched on the same profile. It scored 95 from its saved draft, 640
with the corrected arity alone, 40 with untyped direct global
forwarding, and 0 with the typed record views and global forwarding.
