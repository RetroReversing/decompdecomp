---
title: Direct global state accesses preserve IDO overlay callback scheduling
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A 77-instruction N64 overlay update chooses an input action based on the
controller count, reads the selection result, and installs the appropriate
callback. The positive path sets two limits, queues a callback through a
helper, then updates the cursor and status before selecting one of two
callback pairs. The negative path sets the limits and installs its own
callback. The profile was
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The inherited source scored 915. It ran both initial actions and did
unconditional stores after a conditional callback choice. Correcting those
branches and using typed direct accesses to the global state produced
linked-byte equality. IDO retained the shared address of the global
pointer and allocated a separate load for each field store, including
stores on both sides of the helper call.

Reusing a local pointer with an explicit reload at each site scored 220.
Staging the address of the global pointer scored 1860 when assigned
within each branch and 2715 when assigned before the split. The exact
source scored 250 with `-g3`. Both an explicit early return and an
`else if` matched under the active configuration.
