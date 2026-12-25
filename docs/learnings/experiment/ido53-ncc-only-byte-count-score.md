---
title: A byte-count scoring function exact only under ido-5.3-ncc: 20 left under ido-7.1-ncc after about 90 spellings
kind: experiment
compiler: ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`func_8030A56C` in `aero-fighters-assaul`, IDO C++: it scores a byte count by kind, with `u8` values converted to float
as unsigned (`bgez`, then 2^32 added), which names the C++ front end. Flags
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, typed C++, under `ido-7.1-ncc`: 5247 -> 200 with the loss as a function-level local, -> 20 with the
result in a `u8` local before the return. The same source is 0 under `ido-5.3-ncc`. The app has no `ido-5.3-ncc`, so the
function stays open.

Failed experiments that would otherwise be repeated:

About 90 spellings under `ido-7.1-ncc`: none was exact, and all but one stood at 20 or worse. The 20 is one run of
temporaries, `$t6/$t6/$t7` against the target's `$t7/$t7/$t8`. `((G & 0xFF) & 2)` gives 10 and leads nowhere.

What is controlled evidence and what is one function:

One function. It joins the others exact only with the 5.3 back end behind the C++ front end: a row of temporaries off by
one under 7.1 and 0 under 5.3 is the back end, not the source.
