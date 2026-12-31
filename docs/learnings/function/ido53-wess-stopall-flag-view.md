---
title: IDO 5.3 WESS stop-all sequence flag view
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0
evidence: verified
date: 2026-12-31
---

A 60-instruction WESS sequence stop-all routine checks whether the module is loaded, locks the driver, updates active
sequence flags, queues a command, and unlocks. The public `__wess_seq_stopall` in Doom64-RE commit
`205d765a8e1fa129899cc8be9558358f3a8c6c76`, `doom64/wessapi.c`, provides the operation and its two arguments:
a mute-release choice and an integer duration. Native callers independently pass either two zeroes or a true choice
and the duration. The latter path passes the saved duration's address and a four-byte length to the queue helper.
The saved 2111-point draft had three arguments and an extra sequence-number comparison, neither supported by those
callers or the target.

The public `sequence_status` has a byte of flags and a 24-byte size on the 32-bit ABI. Native code advances by 24,
tests the high bit of the first big-endian word, then writes the first byte three times: set `0x08`, clear `0x20`, and
clear `0x10`. These correspond to public stop, pause and restart flags; the active and handle bits and the unnamed
low three bits remain intact. The public source uses a byte, so an equivalent bitfield view is a reconstruction of
this target's accesses, not evidence that the original declaration used bitfields. The manager's active count and
sequence-table pointer are at offsets 4 and 24, respectively.

A typed reconstruction combining the public operation, the native two-argument interface, and that flag view scored
0 with IDO 5.3 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. A fresh app trial and
save reverified it; an independent saved-state check confirmed all 60 rows. This is one verified function. The source,
types and compiler profile changed together from the saved draft, so the score difference does not isolate a single
compiler rule or establish the layout of other WESS versions.
