---
title: IDO unrolls a typed particle free-list initializer four ways
kind: finding
compiler: IDO 7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

The Quake N64 particle pool initializer links successive records.
The public desktop source shows the same operation in
`R_ClearParticles`. [Official Quake source](https://github.com/id-Software/Quake/blob/master/WinQuake/r_part.c)

The target writes four next pointers per iteration, all at the
same offset within consecutive records. Its cursor steps by four
record widths. The base and end addresses establish a fixed pool
of 1024 records. The final zero store clears the last next
pointer, which the assembler listing names as a separate symbol.

The saved draft modeled the four streams as independent pointers
to words and scored 985. Existing repair families reached 130
through byte-sized pointer steps, initialization order, and
statement order. A single indexed loop using one typed particle
array, followed by clearing the last link, scored 0 under the
same profile. The app independently rejudged and saved it.

The calculation from linked addresses and the typed array
produced the compiler's four-way unroll without extra source
control flow. This is one function. The remaining automation
work is to derive the record layout and alias relationships
before recovering the counted loop.
