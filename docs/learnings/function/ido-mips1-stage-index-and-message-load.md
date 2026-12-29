---
title: IDO MIPS I advances a call argument reload after staging an array index
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 28-instruction N64 notification router calls an index helper and passes a
pointer to the indexed display record along with the original message. The
target reloads the message into `$a1` from its incoming stack home between
`lui` and `addiu` for the display table address. The typed candidate that
called the helper inside the array subscript emitted that reload after the
address setup and scaled-index shift. All other instructions agreed.

The historical draft scored 230 under MIPS II. The MIPS I linked judge
scored 60 with typed display records and the helper's entity argument.
Adding `-g3` to that candidate scored 120. With the original MIPS I trial
flags, assigning the helper result to an index local, copying the original
message to a local on the next statement, and passing both to the final
call scored 0. The compiler kept the argument home and moved its existing
reload two instructions earlier. The app verified byte equality and
applied MIPS I to this function.

The score-60 and score-zero sources isolate the combined index and message
staging change.
A second notification route with a different mode-specific callee also
matched after applying this same source and profile change.
