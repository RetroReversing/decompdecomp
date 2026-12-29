---
title: IDO counted scan uses a for loop with an early break and a full output buffer
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 menu initializer scans fixed-size entries and publishes
the final index. Its draft contains a backward goto and a local that
represents the loop-exit test. It also passes the address of a single
word to a helper that writes a character buffer.

The saved draft scored 493 under MIPS II and 293 under MIPS I.
The all-family pass under MIPS I reached 290. A counted C for loop
with an early break on a zero call result and a direct post-loop
test of the index scored 3, even before fixing the buffer. Declaring
the full 16-byte buffer and correcting pointer types alone scored
293. Together, the changes scored 0 and the app independently
rejudged and saved them.

Both less-than and not-equal loop bounds scored 0 with the typed
buffer. A do loop with an early break scored 60 because the global
base address completed after the initial counter moves. Putting the
call directly in the loop condition as a conjunction scored 1550.

These are controlled comparisons for one function. The repair needs
both the loop shape and the call output extent to reach zero.

A second menu initializer matched with the same typed buffer and
loop on the same profile. Its target selected a different callback
and exited the loop on a nonzero call result, the opposite polarity.
Adapting those two parts took its saved score of 493 to 0. The
app independently verified all 59 instructions.
