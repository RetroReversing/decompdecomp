---
title: IDO MIPS I matches a counted formatted-string row initializer
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 30-instruction N64 initializer stores a float and formats a string into each
row of a fixed-size table. The target uses a saved register for the current row,
steps it by five bytes in the loop branch delay slot, and passes the independent
integer counter to the formatting call.

The machine draft scored 60 under the project's MIPS II profile. It declared
the destination as a scalar and computed a byte offset from the counter inside
a `do`/`while` loop. Declaring a two-dimensional character array, indexing its
rows directly in a counted `for` loop, and using the formatter's variadic
prototype produced score 0 under the MIPS I profile selected from nearby
functions. Both the isolated linked judge and the live app verified the full
match. The app applied the profile to this function.

The measurement covers the C and profile changes together. A follow-up can
isolate the loop shape, destination declaration, or compiler profile if a
similar initializer remains open.
