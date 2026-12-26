---
title: division placed by latency and source order
kind: finding
compiler: SN GCC 2.8.1 -O2 -mips3
evidence: verified
date: 2026-12-26
---

A view-range function (117 instructions, `-G0 -mips3 -O2 -mcpu=VR4300 -mhard-float -mfp64 -mno-check-zero-division`) negates four
offsets, adjusts three packed ranges and divides twice. At 240 the difference was where one `div` stood among the loads above it.

sched.c fills a block from the bottom. A `div` becomes ready 37 cycles above the insn that uses its result (the r4300 latency; r4100
has 35), and at that point the insns ready beside it are taken by priority and then by source order, the later one first (nearer the
bottom). So the source line of an unrelated load decides whether it lands above or below the division, and the insns counted
between them decide which load is ready at all.

Here two edits were needed together: the `z` offset negated right behind `x` (it had been last), and the halfword global read three
times held in a word local set early, beside its sibling global. Each edit alone leaves 240; both give 0. `z` placed before `x`
gives 40.

Read it off `-dS` with -fsched-verbose: find the T of the division's consumer, add 37, and list what the target has above that
point. An edit that must come in a pair looks useless when tried alone, so work out the needed order first.

Exact in the app for one function; the latency and the tie rule are from the compiler's source.
