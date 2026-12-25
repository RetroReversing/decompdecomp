---
title: IDO -O2, only two stack rows left, the first spilled negation above the second - they are elements of a local array
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

The 94-instruction mask leaf of `finding/ido-uopt-spill-slots-spilltemps-then-gettemp.md` (two float loops that start at
the negated step). Every instruction and register was right; the target stores the first `neg.s` at `0x24($sp)` and the
second at `0x20($sp)`, each read back at once. As plain locals the two negations are uopt's own temporaries, and the
first always gets the lower slot.

The source change, and the measured result before and after (scores, the judge used):

3 -> 0 under ido-5.3 (`fast_judge`, then the app). The negations are elements of a local array, and the first loop's entry
test reads the element:

```c
edges[1] = -dx;
x = edges[1];
edges[0] = -dy;
y = edges[0];
if (edges[1] <= lim) {
    do { ... x += dx; i++; } while (x <= lim && i != 4);
}
```

decomp-repair rule `ido_negated_step_pair_frame_array` makes the whole edit from the score-3 C (3 -> 0).

Failed experiments that would otherwise be repeated:

Counts of differing words, from local compiles compared with the target:

- the array with the first loop still a `while` (its entry test then reads `x`): 24, other code.
- only the first negation in an array: 2; only the second: 5.
- another array length (2, 4, 5, 7, 8 words beside eight scalar locals): 5 to 12, stack rows only. With the array the
  parameters' unwritten temporary slots disappear, so the array and the scalars together must fill the frame: 6 words
  with 8 locals, or 4 words with 11.
- about 40,000 local compiles of scalar spellings (statement orders, empty blocks, reused parameters, named or repeated
  subexpressions, pads): none had the target's code with the first slot above the second.

What is controlled evidence and what is one function:

One function. The table above is controlled (one edit at a time from the score-3 C). That the original used an array is
inferred from the slots; its length and its unused elements are not known. A matched function beside it keeps its box in
`f32 edges[4]`.
