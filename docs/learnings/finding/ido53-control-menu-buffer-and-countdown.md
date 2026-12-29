---
title: IDO Control Options text buffer and countdown match together
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-29
---

The Quake N64 Control Options renderer formats a player label into
one stack buffer, draws option values from indexed tables, and
decrements the reset indicator before deciding whether to draw it.

The saved draft scored 692 under its prior profile. Under the
IDO 5.3 MIPS I profile above it scored 57. The existing
`ido_outparam_array_promote` family provided a 36-byte buffer,
dropped a countdown temporary, and wrote the decrement in the
condition. That candidate scored 0 in the isolated judge.

A separate typed candidate used a character array for the buffer,
a variadic formatter declaration, and ordinary array subscripts
for the option tables. It kept the decrement in the condition.
The running app rejudged the candidate and saved it at 0. This
confirms two equivalent source forms for one function. The
individual edits within the existing repair were unmeasured.
